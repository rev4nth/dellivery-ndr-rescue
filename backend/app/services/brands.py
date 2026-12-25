"""Per-brand settings: loading them for the agent and editing them from the console."""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import BrandSettings, NdrCase, Shipment
from app.rules.brand import ACTIONS, DEFAULT_RULES, LANGUAGES, BrandRules, in_order


def rules_from(row: BrandSettings | None) -> BrandRules:
    if row is None:
        return DEFAULT_RULES
    return BrandRules(
        tone=row.tone,
        actions=in_order(row.actions, ACTIONS),
        languages=in_order(row.languages, LANGUAGES) or LANGUAGES,
        voice_call=row.voice_call,
    )


def all_rules(session: Session) -> dict[str, BrandRules]:
    return {row.brand: rules_from(row) for row in session.scalars(select(BrandSettings))}


def list_brands(session: Session) -> list[dict[str, Any]]:
    counts = session.execute(
        select(Shipment.brand, func.count())
        .join(NdrCase, NdrCase.shipment_id == Shipment.id)
        .where(NdrCase.source == "pilot")
        .group_by(Shipment.brand)
        .order_by(Shipment.brand)
    ).all()
    saved = {row.brand: row for row in session.scalars(select(BrandSettings))}
    result = []
    for brand, cases in counts:
        row = saved.get(brand)
        rules = rules_from(row)
        result.append(
            {
                "brand": brand,
                "cases": cases,
                "tone": rules.tone,
                "actions": rules.actions,
                "languages": rules.languages,
                "voice_call": rules.voice_call,
                "changed_by": row.updated_by if row else None,
                "changed_at": row.updated_at if row else None,
            }
        )
    return result


def save(session: Session, brand: str, rules: BrandRules, actor: str) -> None:
    if session.scalar(select(Shipment.id).where(Shipment.brand == brand).limit(1)) is None:
        raise AppError("NOT_FOUND", "No such brand", 404)
    row = session.get(BrandSettings, brand)
    if row is None:
        row = BrandSettings(brand=brand)
        session.add(row)
    row.tone, row.voice_call, row.updated_by = rules.tone, rules.voice_call, actor
    row.actions, row.languages = list(rules.actions), list(rules.languages)
