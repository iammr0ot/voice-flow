import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

from voiceflow.core.exceptions import ConfigurationError


@dataclass(frozen=True, slots=True)
class AppConfig:
    app_name: str = "VoiceFlow"
    data_dir: Path = field(default_factory=lambda: Path.home() / ".voiceflow")
    log_level: str = "INFO"
    default_language: str = "en"
    local_only: bool = True

    def __post_init__(self) -> None:
        if not self.app_name.strip():
            raise ConfigurationError("app_name must not be empty")
        if self.log_level.upper() not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
            raise ConfigurationError(f"Unsupported log level: {self.log_level}")
        if not self.default_language.strip():
            raise ConfigurationError("default_language must not be empty")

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
