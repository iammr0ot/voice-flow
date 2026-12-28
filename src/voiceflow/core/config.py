import json
import os
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

from voiceflow.core.exceptions import ConfigurationError

# Keys that may be changed in settings.json. data_dir and local_only are
# environment-only so a settings file can never silently enable cloud access.
SETTINGS_KEYS = (
    "default_language",
    "whisper_model",
    "whisper_fallback_model",
    "whisper_device",
    "whisper_compute_type",
    "ollama_url",
    "llm_model",
    "llm_cleanup",
    "llm_timeout",
    "llm_num_ctx",
    "llm_keep_alive",
    "microphone",
    "max_record_seconds",
    "hotkey_dictate",
    "hotkey_edit",
    "hotkey_undo",
)


@dataclass(frozen=True, slots=True)
class AppConfig:
    app_name: str = "VoiceFlow"
    data_dir: Path = field(default_factory=lambda: Path.home() / ".voiceflow")
    log_level: str = "INFO"
    default_language: str = "en"
    local_only: bool = True
    whisper_model: str = "large-v3-turbo"
    whisper_fallback_model: str = "small.en"
    whisper_device: str = "cuda"
    whisper_compute_type: str = "float16"
    ollama_url: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen2.5:3b"
    llm_cleanup: bool = True
    llm_timeout: int = 60
    llm_num_ctx: int = 8192
    llm_keep_alive: str = "5m"
    microphone: str = ""
    max_record_seconds: int = 120
    hotkey_dictate: str = "ctrl+alt+space"
    hotkey_edit: str = "ctrl+alt+e"
    hotkey_undo: str = "ctrl+alt+z"

    def __post_init__(self) -> None:
        if not self.app_name.strip():
            raise ConfigurationError("app_name must not be empty")
        if self.log_level.upper() not in {
            "CRITICAL",
            "ERROR",
            "WARNING",
            "INFO",
            "DEBUG",
        }:
            raise ConfigurationError(f"Unsupported log level: {self.log_level}")
        if not self.default_language.strip():
            raise ConfigurationError("default_language must not be empty")
        if self.whisper_device not in {"cuda", "cpu", "auto"}:
            raise ConfigurationError("whisper_device must be cuda, cpu, or auto")
        if min(self.llm_timeout, self.llm_num_ctx, self.max_record_seconds) <= 0:
            raise ConfigurationError("timeouts and limits must be positive")

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "AppConfig":
        values = os.environ if environ is None else environ
        raw_local_only = values.get("VOICEFLOW_LOCAL_ONLY", "true").strip().lower()
        if raw_local_only not in {"1", "0", "true", "false", "yes", "no"}:
            raise ConfigurationError(
                "VOICEFLOW_LOCAL_ONLY must be true/false, yes/no, or 1/0"
            )

        return cls(
            app_name=values.get("VOICEFLOW_APP_NAME", "VoiceFlow"),
            data_dir=Path(
                values.get("VOICEFLOW_DATA_DIR", str(Path.home() / ".voiceflow"))
            ).expanduser(),
            log_level=values.get("VOICEFLOW_LOG_LEVEL", "INFO").upper(),
            default_language=values.get("VOICEFLOW_LANGUAGE", "en"),
            local_only=raw_local_only in {"1", "true", "yes"},
        )

    @property
    def settings_path(self) -> Path:
        return self.data_dir / "settings.json"

    @classmethod
    def load(cls, environ: Mapping[str, str] | None = None) -> "AppConfig":
        """Defaults, then settings.json, then environment variables."""
        values = os.environ if environ is None else environ
        config = cls.from_env(values)
        if not config.settings_path.exists():
            return config
        try:
            data = json.loads(config.settings_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ConfigurationError(f"Cannot read settings.json: {error}") from error
        if not isinstance(data, dict):
            raise ConfigurationError("settings.json must contain a JSON object")

        overrides = {}
        for key in SETTINGS_KEYS:
            if key not in data:
                continue
            if key == "default_language" and "VOICEFLOW_LANGUAGE" in values:
                continue
            if type(data[key]) is not type(getattr(config, key)):
                raise ConfigurationError(f"settings.json: wrong type for {key}")
            overrides[key] = data[key]
        return replace(config, **overrides)

    def save_settings(self) -> None:
        values = asdict(self)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        temporary = self.settings_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps({key: values[key] for key in SETTINGS_KEYS}, indent=2),
            encoding="utf-8",
        )
        os.replace(temporary, self.settings_path)
