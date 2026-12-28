import logging
from dataclasses import dataclass

from voiceflow.core.exceptions import ProviderError
from voiceflow.core.interfaces import LLMProvider
from voiceflow.domain.text import is_faithful, strip_fillers

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Cleanup:
    text: str
    needs_review: bool = False
    warning: str = ""


class DictationService:
    def __init__(self, llm: LLMProvider | None) -> None:
        self._llm = llm

    def clean(self, raw_text: str) -> Cleanup:
        """Never fails: the rule-cleaned transcript is the fallback."""
        basic = strip_fillers(raw_text)
        if self._llm is None or not basic:
            return Cleanup(basic)
        try:
            cleaned = self._llm.clean_text(basic)
        except ProviderError as error:
            log.warning("LLM cleanup failed: %s", type(error).__name__)
            return Cleanup(basic, warning=f"{error} Inserted without AI cleanup.")
        if not cleaned.strip():
            return Cleanup(basic, warning="The model returned nothing; used original.")
        return Cleanup(cleaned.strip(), needs_review=not is_faithful(basic, cleaned))
