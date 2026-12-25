"""Store NDR events exactly once and queue outreach for new, eligible cases."""

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.database import run_db
from app.core.logging import get_logger
from app.integrations.tms import TmsClient
from app.models import (
    BackgroundJob,
    Customer,
    NdrCase,
    Shipment,
    SyncCheckpoint,
    TimelineEvent,
)
from app.models.base import new_uuid
from app.workers.jobs import JobType

logger = get_logger(__name__)

CHECKPOINT = "ndr_open_feed"


def insert_ignore(session: Session, model: type, rows: list[dict], conflict: str) -> None:
    if not rows:
        return
    maker = sqlite_insert if session.get_bind().dialect.name == "sqlite" else pg_insert
    session.execute(maker(model).values(rows).on_conflict_do_nothing(index_elements=[conflict]))


def _usable(event: dict[str, Any]) -> bool:
    """One malformed event is skipped and logged, so it cannot block the rest of the feed."""
    try:
        datetime.fromisoformat(event["attempted_at"])
        complete = all(event[key] for key in ("ndr_id", "awb", "brand", "reason_code"))
        complete = complete and bool(event["customer"]["phone"]) and "name" in event["customer"]
        complete = complete and all(key in event["address"] for key in ("line1", "city", "pincode"))
        event["cod_amount"], event["payment_mode"], event["courier_remark"], event["attempt_no"]
    except (KeyError, TypeError, ValueError):
        complete = False
    if not complete:
        logger.error("skipped a malformed NDR event ndr_id=%s", event.get("ndr_id"))
    return complete


def store_events(
    session: Session, events: list[dict[str, Any]], source: str = "pilot", outreach: bool = True
) -> int:
    """Bulk upsert one page. Returns the number of cases that did not exist before."""
    unique = {event["ndr_id"]: event for event in events if _usable(event)}
    known = set(session.scalars(select(NdrCase.ndr_id).where(NdrCase.ndr_id.in_(unique))))
    fresh = [event for ndr_id, event in unique.items() if ndr_id not in known]
    if not fresh:
        return 0

    awbs = [event["awb"] for event in fresh]
    shipments = dict(
        session.execute(select(Shipment.awb, Shipment.id).where(Shipment.awb.in_(awbs))).all()
    )
    customers, new_shipments = [], []
    for event in fresh:
        if event["awb"] in shipments:
            continue
        customer_id, shipment_id = new_uuid(), new_uuid()
        shipments[event["awb"]] = shipment_id
        person, address = event["customer"], event["address"]
        customers.append(
            {
                "id": customer_id,
                "display_name": person["name"],
                "phone_e164": person["phone"],
                "preferred_language": person.get("preferred_language"),
            }
        )
        new_shipments.append(
            {
                "id": shipment_id,
                "awb": event["awb"],
                "customer_id": customer_id,
                "brand": event["brand"],
                "payment_mode": event["payment_mode"],
                "cod_amount": event["cod_amount"],
                "address_line1": address["line1"],
                "landmark": address.get("landmark"),
                "city": address["city"],
                "pincode": address["pincode"],
                "tms_status": "NDR",
                "opted_out": False,
                "items": event.get("items") or [],
            }
        )
    if customers:
        session.execute(Customer.__table__.insert(), customers)
        session.execute(Shipment.__table__.insert(), new_shipments)

    now = utcnow()
    cases = [
        {
            "id": new_uuid(),
            "ndr_id": event["ndr_id"],
            "shipment_id": shipments[event["awb"]],
            "reason_code": event["reason_code"],
            "courier_remark": event["courier_remark"],
            "attempt_no": event["attempt_no"],
            "attempted_at": datetime.fromisoformat(event["attempted_at"]),
            "status": "outreach_queued" if outreach else "ingested",
            "source": source,
        }
        for event in fresh
    ]
    insert_ignore(session, NdrCase, cases, "ndr_id")
    session.execute(
        TimelineEvent.__table__.insert(),
        [
            {
                "id": new_uuid(),
                "case_id": case["id"],
                "event_type": "ndr_received",
                "detail": {"reason": case["reason_code"], "remark": case["courier_remark"]},
                "created_at": now,
            }
            for case in cases
        ],
    )
    if outreach:
        insert_ignore(
            session,
            BackgroundJob,
            [
                {
                    "id": new_uuid(),
                    "job_type": JobType.OUTREACH,
                    "payload": {"case_id": case["id"]},
                    "status": "pending",
                    "run_after": now,
                    "attempts": 0,
                    "dedupe_key": f"outreach:{case['ndr_id']}",
                }
                for case in cases
            ],
            "dedupe_key",
        )
    return len(cases)


def _checkpoint(session: Session) -> SyncCheckpoint:
    row = session.get(SyncCheckpoint, CHECKPOINT)
    if row is None:
        row = SyncCheckpoint(name=CHECKPOINT, next_page=1, status="idle", detail={})
        session.add(row)
        session.flush()
    return row


async def poll_open_ndrs(client: TmsClient) -> dict[str, int]:
    """Walk the open feed. A crash resumes from the last unfinished page.

    The feed shrinks while we walk it (resolved NDRs leave the open list), so a resumed or
    long walk steps back one page; `ndr_id` uniqueness makes the overlap harmless.
    """

    def begin(session: Session) -> int:
        row = _checkpoint(session)
        row.status = "running"
        return max(1, row.next_page - 1)

    page: int | None = await run_db(begin)
    seen = created = pages = 0
    try:
        while page:
            body = await client.list_ndrs(page)
            events, current, following = body["data"], page, body.get("next_page")
            total = body.get("total")

            def save(
                session: Session,
                rows=events,
                here=current,
                after=following,
                total=total,
            ) -> int:
                added = store_events(session, rows)
                row = _checkpoint(session)
                row.next_page = after or 1
                row.detail = {"last_page": here, "total": total}
                if not after:
                    row.status, row.last_completed_at = "idle", utcnow()
                return added

            created += await run_db(save)
            seen += len(events)
            pages += 1
            page = following
    except Exception as exc:
        reason = type(exc).__name__

        def fail(session: Session) -> None:
            row = _checkpoint(session)
            row.status, row.detail = "failed", {**row.detail, "error": reason}

        await run_db(fail)
        raise
    logger.info("poll complete pages=%s seen=%s created=%s", pages, seen, created)
    return {"pages": pages, "seen": seen, "created": created}
