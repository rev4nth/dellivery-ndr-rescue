from enum import StrEnum


class JobType(StrEnum):
    INGEST_POLL = "ingest_poll"
    OUTREACH = "outreach"
    REMINDER = "reminder"
    ESCALATE = "escalate"
    WRITE_RETRY = "write_retry"
