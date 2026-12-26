from pathlib import Path

import pytest

from voiceflow.core.config import AppConfig
from voiceflow.core.exceptions import ConfigurationError


def test_config_reads_environment_without_mutating_process_environment() -> None:
    config = AppConfig.from_env(
        {
            "VOICEFLOW_DATA_DIR": "~/voiceflow-data",
            "VOICEFLOW_LOG_LEVEL": "debug",
            "VOICEFLOW_LOCAL_ONLY": "no",
        }
    )

    assert config.data_dir == Path.home() / "voiceflow-data"
    assert config.log_level == "DEBUG"
    assert config.local_only is False


def test_config_defaults_to_local_processing() -> None:
    assert AppConfig.from_env({}).local_only is True


def test_config_rejects_invalid_local_only_value() -> None:
    with pytest.raises(ConfigurationError, match="VOICEFLOW_LOCAL_ONLY"):
        AppConfig.from_env({"VOICEFLOW_LOCAL_ONLY": "sometimes"})


def test_config_rejects_unknown_log_level() -> None:
    with pytest.raises(ConfigurationError, match="Unsupported log level"):
        AppConfig(log_level="VERBOSE")
