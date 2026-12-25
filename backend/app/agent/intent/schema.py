import datetime as dt
from enum import StrEnum

from pydantic import BaseModel, Field


class IntentName(StrEnum):
    RESCHEDULE = "reschedule"
    ADDRESS_UPDATE = "address_update"
    PREPAID = "prepaid"
    REFUSAL = "refusal"
    OPT_OUT = "opt_out"
    CONFIRM = "confirm"
    DENY = "deny"
    DISCOUNT_OR_REFUND = "discount_or_refund"
    HUMAN = "human"
    QUESTION = "question"
    ABUSE = "abuse"
    OFF_TOPIC = "off_topic"
    UNCLEAR = "unclear"


class ModelReading(BaseModel):
    """What the LLM may tell us. Validated here, then checked again by the rules."""

    intent: IntentName
    language: str = "en"
    confidence: float = Field(default=0.5, ge=0, le=1)
    day_offset: int | None = Field(default=None, ge=0, le=60)
    slot: str | None = Field(default=None, pattern="^(morning|afternoon|evening)$")
    refusal_reason: str | None = Field(default=None, pattern="^(not_ordered|not_wanted)$")
    reply: str = Field(default="", max_length=600)


class CustomerIntent(BaseModel):
    """The merged, final reading of one customer message."""

    name: IntentName
    language: str | None = None
    confidence: float = Field(default=1.0, ge=0, le=1)
    source: str = "rules"  # rules | llm
    date: dt.date | None = None
    slot: str | None = None
    ambiguous_when: bool = False
    affirmed: bool = False  # opens with a clear yes, whatever else it says
    address: dict[str, str] = Field(default_factory=dict)
    refusal_reason: str = "not_wanted"
    reply: str = ""  # free-form LLM text; only used for questions and small talk
