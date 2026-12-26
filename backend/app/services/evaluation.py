"""Starts a conversation for the official evaluation hooks with the caller's TMS key."""

import asyncio

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import run_db
from app.core.errors import AppError
from app.integrations.tms import TmsClient, TmsRejected, TmsUnavailable
from app.integrations.tms.registry import client_for_key
from app.models import BrandSettings, Conversation, Customer, NdrCase, Shipment
from app.services import eval_keys
from app.services.brands import rules_from
from app.services.conversations import handle_customer_message, open_conversation
from app.services.ingestion import store_events
from app.services.writeback import apply_shipment_state


async def start(awb: str, api_key: str) -> tuple[str, list[str]]:
    try:
        base_url, ndr, shipment = await _find(awb, api_key)
    except TmsRejected as exc:
        status = 401 if exc.status == 401 else 404
        raise AppError(exc.code or "TMS_REJECTED", "The TMS rejected this request", status) from exc
    except TmsUnavailable as exc:
        raise AppError("TMS_UNAVAILABLE", "The TMS is not responding", 503) from exc
    if ndr is None:
        raise AppError("NOT_FOUND", "No NDR for this AWB", 404)

    pilot = api_key == get_settings().tms_api_key and not base_url

    def create(session: Session) -> tuple[str, list[str]]:
        store_events(session, [ndr], source="pilot" if pilot else "eval", outreach=False)
        case, row, customer = session.execute(
            select(NdrCase, Shipment, Customer)
            .join(Shipment, NdrCase.shipment_id == Shipment.id)
            .join(Customer, Shipment.customer_id == Customer.id)
            .where(NdrCase.ndr_id == ndr["ndr_id"])
        ).one()
        apply_shipment_state(row, shipment)
        session.execute(
            update(Conversation)
            .where(Conversation.case_id == case.id, Conversation.is_current)
            .values(is_current=False)
        )
        case.resolution = case.resolved_at = case.escalated_at = case.escalation_reason = None
        conversation, text = open_conversation(
            session, case, row, customer, rules_from(session.get(BrandSettings, row.brand))
        )
        return conversation.id, [text]

    try:
        conversation_id, messages = await run_db(create)
    except IntegrityError:  # another start for this AWB won the race; now its rows exist
        conversation_id, messages = await run_db(create)
    await eval_keys.remember(conversation_id, f"{api_key} {base_url}".strip())
    return conversation_id, messages


async def deliver(conversation_id: str, text: str) -> list[str]:
    saved = await eval_keys.recall(conversation_id)
    if saved is None:
        raise AppError("NOT_FOUND", "No active evaluation conversation with this id", 404)
    api_key, _, base_url = saved.partition(" ")
    return await handle_customer_message(conversation_id, text, _client(api_key, base_url))


def _client(api_key: str, base_url: str) -> TmsClient:
    return client_for_key(api_key, base_url=base_url) if base_url else client_for_key(api_key)


async def _find(awb: str, api_key: str) -> tuple[str, dict | None, dict]:
    """Read the parcel where this key is valid: the usual TMS, or the extra one if it is set.

    Both are asked at the same time, so one that is down does not delay the other. Returns an
    empty address for the usual one.
    """
    extra = get_settings().tms_eval_extra_url
    addresses = ["", extra] if extra else [""]

    async def look(base_url: str) -> tuple[str, dict | None, dict]:
        client = _client(api_key, base_url)
        ndr, shipment = await asyncio.gather(client.get_ndr(awb), client.get_shipment(awb))
        return base_url, ndr, shipment

    tasks = [asyncio.create_task(look(address)) for address in addresses]
    problems: list[TmsRejected | TmsUnavailable] = []
    try:
        for finished in asyncio.as_completed(tasks):
            try:
                return await finished
            except (TmsRejected, TmsUnavailable) as exc:
                problems.append(exc)
    finally:
        for task in tasks:
            task.cancel()
            # The slower answer is not needed; without this its error would be logged as lost.
            task.add_done_callback(lambda done: done.cancelled() or done.exception())
    # The most useful answer first: the key works but the parcel is unknown, then "try again
    # later", and "wrong key" only if every address said so.
    raise min(problems, key=_usefulness)


def _usefulness(exc: TmsRejected | TmsUnavailable) -> int:
    if isinstance(exc, TmsUnavailable):
        return 1
    return 2 if exc.status == 401 else 0
