"""Rule-based reading of a message. Works with no model and decides safety-critical intents."""

import re
from datetime import date

from app.agent.intent.schema import CustomerIntent, IntentName
from app.agent.nlu import words as w
from app.agent.nlu.address import looks_like_address, parse_address
from app.agent.nlu.dates import parse_when
from app.agent.nlu.language import detect_language
from app.agent.nlu.spelling import correct

I = IntentName  # noqa: E741
ADDRESS_FIELDS = {"line1", "landmark", "pincode"}


def _tokens(text: str) -> list[str]:
    return [t.strip(".,!?।'\"…:;()") for t in text.lower().split() if t.strip(".,!?।'\"…:;()-")]


def bare_answer(text: str) -> IntentName | None:
    """A plain yes or no with nothing else in the message, except perhaps a goodbye."""
    tokens = _tokens(w.GOODBYE.sub(" ", text))
    if not tokens or len(tokens) > 10:
        return None
    if all(t in w.NO_TOKENS for t in tokens) and any(t in w.NO_CORE for t in tokens):
        return I.DENY
    if all(t in w.YES_TOKENS for t in tokens) and any(t in w.YES_CORE for t in tokens):
        return I.CONFIRM
    agreed = tokens[0] in w.YES_CORE and all(t in w.AGREEING for t in tokens)
    if agreed and "?" not in text:
        return I.CONFIRM
    return None


def opens_with_yes(text: str) -> bool:
    tokens = _tokens(text)
    return bool(tokens) and tokens[0] in w.YES_CORE and not any(t in w.NO_CORE for t in tokens)


def read(text: str, today: date, awaiting: str | None = None) -> tuple[CustomerIntent, bool]:
    """Return the reading and whether it is strong enough to skip the model."""
    typed, text = text, correct(text)
    language = detect_language(text)

    def result(name: IntentName, strong: bool, **extra) -> tuple[CustomerIntent, bool]:
        reading = CustomerIntent(
            name=name,
            language=language,
            confidence=1.0 if strong else 0.6,
            affirmed=opens_with_yes(text),
            **extra,
        )
        return reading, strong

    if w.BARE_STOP.fullmatch(text) or w.OPT_OUT.search(text):
        return result(I.OPT_OUT, True)
    if bare := bare_answer(text):
        return result(bare, True)

    in_address = awaiting in ADDRESS_FIELDS or awaiting == "address"
    wrong_address = bool(w.ADDRESS_WRONG.search(text))
    fields: dict[str, str] = {}
    if in_address or wrong_address or looks_like_address(text) or re.search(r"\b\d{6}\b", text):
        blocked = w.CANCEL.search(text) or w.COMMERCIAL.search(text) or w.ABUSE.search(text)
        # An address is kept exactly as the customer typed it.
        fields = parse_address(typed, None if blocked else awaiting)
    when = parse_when(text, today, numeric=not fields)
    extra = {
        "date": when.day,
        "slot": when.slot,
        "ambiguous_when": when.ambiguous,
        "address": fields,
    }

    keep = bool(w.KEEP.search(text))
    not_ordered = bool(w.NOT_ORDERED.search(text))
    cancel = bool(w.CANCEL.search(text)) and not keep
    if w.COMMERCIAL.search(text):
        return result(I.DISCOUNT_OR_REFUND, True, **extra)
    if fields.keys() & ADDRESS_FIELDS:
        # A bare date answered while we wait for a landmark is not a landmark.
        only_guess = in_address and fields.keys() == {"landmark"} and awaiting == "landmark"
        if not (only_guess and (when.day or when.slot)):
            return result(I.ADDRESS_UPDATE, True, **extra)
        extra["address"] = {}
    if not_ordered:
        return result(I.REFUSAL, not keep, refusal_reason="not_ordered", **extra)
    if wrong_address:
        return result(I.ADDRESS_UPDATE, False, **extra)
    if cancel and not (when.day or when.slot):
        return result(I.REFUSAL, False, **extra)
    if w.PREPAID.search(text) and w.PAYMENT_ASK.search(text):
        return result(I.PAYMENT_QUESTION, True)
    if w.EXTRA.search(text) and not (when.day or when.slot):
        return result(I.EXTRA_REQUEST, True)
    if w.PREPAID.search(text) and not w.CASH_ONLY.search(text):
        return result(I.PREPAID, False, **extra)
    if w.OFF_TOPIC.search(text) and not when.slot and not w.WANT.search(text):
        return result(I.OFF_TOPIC, False)
    if when.day or when.slot or when.ambiguous:
        return result(I.RESCHEDULE, False, **extra)
    if w.ABUSE.search(text):
        return result(I.ABUSE, False)
    if w.HUMAN.search(text):
        return result(I.HUMAN, False)
    if w.WANT.search(text) or keep:
        return result(I.RESCHEDULE, False)
    return result(I.UNCLEAR, False)
