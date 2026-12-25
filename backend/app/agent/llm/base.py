from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class LLMUsage:
    provider: str
    model: str
    ok: bool
    prompt_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    error: str | None = None


@dataclass(frozen=True)
class LLMResult:
    data: dict[str, Any]
    usage: LLMUsage


class LLMError(Exception):
    def __init__(self, code: str, retired: bool = False, retry_after: float | None = None) -> None:
        self.code = code
        self.retry_after = retry_after  # seconds, when the provider names a delay
        self.retired = retired  # the model no longer exists for this key
        super().__init__(code)


class LLMProvider(Protocol):
    """Implement this to add another provider, for example Ollama."""

    name: str

    async def generate_json(
        self, model: str, system: str, prompt: str, schema: dict[str, Any], timeout: float
    ) -> LLMResult: ...
