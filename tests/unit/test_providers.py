import pytest

from voiceflow.application.dictation import DictationService
from voiceflow.core.config import AppConfig
from voiceflow.core.exceptions import ConfigurationError, ProviderError
from voiceflow.infrastructure.ollama import OllamaProvider


def test_local_only_rejects_a_remote_model_server() -> None:
    with pytest.raises(ConfigurationError):
        OllamaProvider("http://example.com:11434", "model")


def test_failed_cleanup_keeps_the_transcript() -> None:
    class Broken:
        def clean_text(self, text: str) -> str:
            raise ProviderError("Ollama is not reachable.")

    cleanup = DictationService(Broken()).clean("um keep this")

    assert cleanup.text == "keep this"
    assert cleanup.warning


def test_settings_file_cannot_disable_local_only(tmp_path) -> None:
    (tmp_path / "settings.json").write_text(
        '{"local_only": false, "llm_model": "other"}', encoding="utf-8"
    )

    config = AppConfig.load({"VOICEFLOW_DATA_DIR": str(tmp_path)})

    assert config.local_only is True
    assert config.llm_model == "other"
