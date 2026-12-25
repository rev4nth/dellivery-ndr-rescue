from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any

from app.rules.brand import DEFAULT_RULES, BrandRules


class State(StrEnum):
    OUTREACH_PENDING = "outreach_pending"
    AWAITING_CUSTOMER = "awaiting_customer"
    COLLECTING_DETAILS = "collecting_details"
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    ACTION_PENDING = "action_pending"
    RESOLVED = "resolved"
    RTO_CONFIRMED = "rto_confirmed"
    OPTED_OUT = "opted_out"
    ESCALATED = "escalated"
    CLOSED = "closed"


@dataclass
class Memory:
    """Everything the agent remembers between turns. Persisted in conversations.context."""

    topic: str = ""  # the action being worked on
    awaiting: str = ""  # the field we last asked for
    date: str = ""
    slot: str = ""
    address: dict[str, str] = field(default_factory=dict)
    pincode_ok: str = ""  # the last pincode the TMS accepted
    pending: list[dict[str, Any]] = field(default_factory=list)  # waiting for a yes
    done: list[str] = field(default_factory=list)
    refusal_reason: str = "not_wanted"
    misses: int = 0
    closing: bool = False  # on a call: we just asked "is there anything else?"

    @classmethod
    def load(cls, raw: dict[str, Any] | None) -> "Memory":
        known = cls.__dataclass_fields__
        return cls(**{key: value for key, value in (raw or {}).items() if key in known})

    def dump(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ShipmentFacts:
    case_id: str
    awb: str
    brand: str
    item: str
    amount: int
    city: str
    reason: str
    first_name: str
    tms_status: str = "NDR"
    payment_link: str = ""
    rules: BrandRules = DEFAULT_RULES


@dataclass
class Outcome:
    """What one turn decided. The engine persists it."""

    replies: list[str] = field(default_factory=list)
    state: State = State.AWAITING_CUSTOMER
    resolution: str = ""
    escalate: str = ""
    events: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
