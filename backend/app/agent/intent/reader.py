"""Combine the local rules with the model's reading of the redacted message."""

from dataclasses import dataclass, field
from datetime import timedelta

from app.agent.intent import rules
from app.agent.intent.schema import CustomerIntent, IntentName, ModelReading
from app.agent.llm import LlmRouter, LLMUsage
from app.agent.nlu.language import LANGUAGES
from app.agent.nlu.redact import redact
from app.agent.prompts.understand import SCHEMA, SYSTEM, build_prompt
from app.core.clock import now_ist

I = IntentName  # noqa: E741
# Whose words a customer may see. Asked "may I open the parcel first?", the two Groq models gave
# opposite, invented answers, so Groq only tells us what the customer means.
REPLY_WRITERS = {"gemini"}


@dataclass
class ReadContext:
    awaiting: str | None = None
    language: str = "en"
    facts: dict[str, str] = field(default_factory=dict)
    history: list[str] = field(default_factory=list)  # already redacted
    private: list[str] = field(default_factory=list)  # name, phone, address values


async def read_message(
    llm: LlmRouter, text: str, context: ReadContext
) -> tuple[CustomerIntent, list[LLMUsage]]:
    today = now_ist().date()
    local, strong = rules.read(text, today, context.awaiting)
    if strong:
        return local, []

    in_address = context.awaiting in rules.ADDRESS_FIELDS or local.name is I.ADDRESS_UPDATE
    safe_text = redact(text, context.private, address_context=in_address)
    facts = {"today": today.strftime("%A %d %B %Y"), **context.facts}
    result, usage = await llm.generate_json(
        SYSTEM, build_prompt(facts, context.history, safe_text), SCHEMA, _usable
    )
    model = ModelReading.lenient(result.data) if result else None
    if model is None:
        local.fallback = True
        return local, usage
    if result.usage.provider not in REPLY_WRITERS:
        model.reply = ""
    return merge(local, model, today), usage


def _usable(data: dict) -> bool:
    """An answer without a valid intent is useless, so the next model is asked."""
    return ModelReading.lenient(data) is not None


def merge(local: CustomerIntent, model: ModelReading, today) -> CustomerIntent:
    """The model decides meaning. Dates, slots and address fields come from the local parser
    whenever it found them, and the model can never undo a rule-detected opt-out."""
    name = model.intent
    if model.confidence < 0.45 and local.name is not I.UNCLEAR:
        name = local.name
    if local.date and local.slot and name in {I.CONFIRM, I.UNCLEAR, I.QUESTION, I.OFF_TOPIC}:
        name = I.RESCHEDULE
    if name is I.OPT_OUT and local.name is I.ABUSE:
        name = I.ABUSE

    day = local.date
    if day is None and not local.ambiguous_when and model.day_offset is not None:
        day = today + timedelta(days=model.day_offset)
    language = local.language or (model.language if model.language in LANGUAGES else None)
    return CustomerIntent(
        name=name,
        language=language,
        confidence=model.confidence,
        source="llm",
        date=day,
        slot=local.slot or (None if local.ambiguous_when else model.slot),
        ambiguous_when=local.ambiguous_when,
        affirmed=local.affirmed,
        address=local.address,
        refusal_reason=model.refusal_reason or local.refusal_reason,
        reply=model.reply.strip(),
    )
