"""Safe TMS writes.

The key and payload are committed before the request leaves. An uncertain outcome is settled by
reading the shipment, and only the same key and payload are ever retried. Every "success" is
compared with what was requested, because the TMS answers a reused key with the old result, and
is only reported after the shipment has been read back.
"""

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import run_db
from app.core.logging import get_logger
from app.integrations.tms import TmsClient, TmsRejected, TmsUnavailable
from app.models import Action, Conversation, NdrCase, Shipment, TimelineEvent
from app.models.base import new_uuid

logger = get_logger(__name__)

OPERATIONS = {
    "reattempt": "reattempt",
    "address_update": "address",
    "prepaid": "payment-mode",
    "rto": "rto",
    "opt_out": "opt-out",
}
MAX_ATTEMPTS = 5
DEADLINE_SECONDS = 45.0


@dataclass(frozen=True)
class WriteResult:
    status: str  # succeeded | failed | unknown
    code: str = ""
    shipment: dict[str, Any] | None = None

    @property
    def ok(self) -> bool:
        return self.status == "succeeded"


def is_applied(action_type: str, payload: dict[str, Any], shipment: dict[str, Any]) -> bool:
    """Does TMS state already show the requested outcome?"""
    if action_type == "reattempt":
        booked = shipment.get("next_attempt") or {}
        return (
            shipment.get("status") == "REATTEMPT_SCHEDULED"
            and booked.get("date") == payload["date"]
            and booked.get("slot") == payload["slot"]
        )
    if action_type == "address_update":
        current = shipment.get("address") or {}
        return all(
            _norm(current.get(field)) == _norm(payload[field])
            for field in ("line1", "landmark", "city", "pincode")
        )
    if action_type == "prepaid":
        mode = str(shipment.get("payment_mode") or "")
        return mode.startswith("PREPAID") and bool(shipment.get("payment_link"))
    if action_type == "rto":
        return shipment.get("status") == "RTO_CONFIRMED"
    if action_type == "opt_out":
        return shipment.get("opted_out") is True
    raise ValueError(action_type)


def _norm(value: Any) -> str:
    return " ".join(str(value or "").split()).casefold()


def make_key(ndr_id: str, action_type: str, payload: dict[str, Any], epoch: int) -> str:
    """`epoch` counts earlier successful writes, so A -> B -> A is three operations, while a
    retry of an unsettled operation always produces the same key."""
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
    return f"{ndr_id}:{action_type}:{epoch}:{digest}"


def _open_action(
    session: Session, case_id: str, action_type: str, payload: dict[str, Any]
) -> tuple[str, str] | None:
    """Returns None if a person took the conversation over in the meantime."""
    ndr_id, taken_over = session.execute(
        select(NdrCase.ndr_id, Conversation.human_takeover)
        .outerjoin(Conversation, (Conversation.case_id == NdrCase.id) & Conversation.is_current)
        .where(NdrCase.id == case_id)
    ).one()
    if taken_over and action_type != "opt_out":
        return None
    earlier = session.scalars(select(Action).where(Action.case_id == case_id)).all()
    epoch = sum(action.status == "succeeded" for action in earlier)
    key = make_key(ndr_id, action_type, payload, epoch)
    action = next((action for action in earlier if action.idempotency_key == key), None)
    if action is None:
        action = Action(
            id=new_uuid(),
            case_id=case_id,
            action_type=action_type,
            idempotency_key=key,
            request_payload=payload,
            status="pending",
        )
        session.add(action)
        session.add(
            TimelineEvent(
                case_id=case_id, event_type="tms_action_requested", detail={"action": action_type}
            )
        )
    return action.id, key


async def execute_write(
    client: TmsClient, case_id: str, awb: str, action_type: str, payload: dict[str, Any]
) -> WriteResult:
    opened = await run_db(lambda s: _open_action(s, case_id, action_type, payload))
    if opened is None:
        return WriteResult("failed", "TAKEN_OVER")
    action_id, key = opened
    result, note, attempts = await _drive(client, awb, action_type, payload, key)
    await run_db(lambda s: _settle(s, action_id, result, note, attempts))
    # `note` can quote the TMS, which may repeat a pincode, so it is stored but not logged.
    logger.info(
        "write %s awb=%s -> %s %s attempts=%s",
        action_type,
        awb,
        result.status,
        result.code,
        attempts,
    )
    return result


async def _drive(
    client: TmsClient, awb: str, action_type: str, payload: dict[str, Any], key: str
) -> tuple[WriteResult, str, int]:
    started = time.monotonic()
    try:
        shipment = await client.get_shipment(awb)
    except TmsRejected as exc:
        return WriteResult("failed", exc.code), "shipment read rejected", 0
    except TmsUnavailable as exc:
        return WriteResult("unknown", exc.code), "TMS unreachable; nothing was sent", 0

    if is_applied(action_type, payload, shipment):
        return WriteResult("succeeded", shipment=shipment), "already applied; no write sent", 0
    if shipment.get("opted_out") and action_type != "opt_out":
        return WriteResult("failed", "OPTED_OUT", shipment), "customer opted out", 0

    code = ""
    attempt = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            body = await client.write(awb, OPERATIONS[action_type], payload, key)
            code = "" if is_applied(action_type, payload, body) else "MISMATCH"
        except TmsRejected as exc:
            return WriteResult("failed", exc.code, shipment), str(exc), attempt
        except TmsUnavailable as exc:
            code = exc.code
            await client.backoff(attempt, exc)
        # Whatever the answer said, or if it was lost, the shipment itself is the authority.
        try:
            shipment = await client.get_shipment(awb)
            if is_applied(action_type, payload, shipment):
                return (
                    WriteResult("succeeded", shipment=shipment),
                    "confirmed by read-back",
                    attempt,
                )
        except (TmsUnavailable, TmsRejected) as exc:
            code = exc.code
        if code == "MISMATCH" or time.monotonic() - started > DEADLINE_SECONDS:
            break
    return WriteResult("unknown", code or "NOT_VISIBLE", shipment), "outcome not confirmed", attempt


def _settle(
    session: Session, action_id: str, result: WriteResult, note: str, attempts: int
) -> None:
    action, shipment = session.execute(
        select(Action, Shipment)
        .join(NdrCase, Action.case_id == NdrCase.id)
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .where(Action.id == action_id)
    ).one()
    action.status = result.status
    action.last_error = None if result.ok else f"{result.code}: {note}"[:500]
    if result.shipment:
        action.tms_response = _without_timeline(result.shipment)
        apply_shipment_state(shipment, result.shipment)
    session.add(
        TimelineEvent(
            case_id=action.case_id,
            event_type=f"tms_action_{result.status}",
            detail={
                "action": action.action_type,
                "code": result.code,
                "note": note,
                "attempts": attempts,
            },
        )
    )


def _without_timeline(shipment: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in shipment.items() if key != "timeline"}


def apply_shipment_state(row: Shipment, tms: dict[str, Any]) -> None:
    row.tms_status = tms.get("status") or row.tms_status
    row.payment_mode = tms.get("payment_mode") or row.payment_mode
    row.payment_link = tms.get("payment_link") or row.payment_link
    row.next_attempt = tms.get("next_attempt")
    row.opted_out = bool(tms.get("opted_out"))
    address = tms.get("address") or {}
    row.address_line1 = address.get("line1") or row.address_line1
    row.landmark = address.get("landmark") or row.landmark
    row.city = address.get("city") or row.city
    row.pincode = address.get("pincode") or row.pincode
