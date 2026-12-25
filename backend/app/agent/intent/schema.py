import datetime as dt
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, ValidationError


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
    PAYMENT_QUESTION = "payment_question"
    EXTRA_REQUEST = "extra_request"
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

    @classmethod
    def lenient(cls, data: dict[str, Any]) -> "ModelReading | None":
        """Drop optional fields that are out of range. Without a valid intent, return None."""
        try:
            return cls.model_validate(data)
        except ValidationError as exc:
            wrong = {str(error["loc"][0]) for error in exc.errors() if error["loc"]}
        if "intent" in wrong:
            return None
        try:
            return cls.model_validate({k: v for k, v in data.items() if k not in wrong})
        except ValidationError:
            return None


class CustomerIntent(BaseModel):
    """The merged, final reading of one customer message."""

    name: IntentName
    language: str | None = None
    confidence: float = Field(default=1.0, ge=0, le=1)
    source: str = "rules"  # rules | llm
    fallback: bool = False  # the model was asked and gave nothing usable
    date: dt.date | None = None
    slot: str | None = None
    ambiguous_when: bool = False
    affirmed: bool = False  # opens with a clear yes, whatever else it says
    address: dict[str, str] = Field(default_factory=dict)
    refusal_reason: str = "not_wanted"
    reply: str = ""  # free-form LLM text; only used for questions and small talk
