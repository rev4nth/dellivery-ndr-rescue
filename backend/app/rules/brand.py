"""What the agent may do for one brand. Safety rules (STOP, promises, consent) are not settings."""

from collections.abc import Iterable
from dataclasses import dataclass

ACTIONS = ("reattempt", "address_update", "prepaid", "rto")
LANGUAGES = ("en", "hi", "hinglish", "ta")
TONES = ("standard", "friendly", "formal")
CLOSEST = {"hi": "hinglish", "hinglish": "hi"}


@dataclass(frozen=True)
class BrandRules:
    tone: str = "standard"
    actions: tuple[str, ...] = ACTIONS
    languages: tuple[str, ...] = LANGUAGES
    voice_call: bool = False

    def allows(self, action: str) -> bool:
        return action == "opt_out" or action in self.actions

    def reply_language(self, wanted: str) -> str:
        """The customer's language if the brand has it, otherwise the closest one it has."""
        for language in (wanted, CLOSEST.get(wanted), "en"):
            if language in self.languages:
                return language
        return self.languages[0]


DEFAULT_RULES = BrandRules()


def in_order(values: Iterable[str], known: tuple[str, ...]) -> tuple[str, ...]:
    chosen = set(values)
    return tuple(value for value in known if value in chosen)
