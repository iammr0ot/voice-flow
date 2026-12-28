"""Rotating file logging. Never log audio, transcripts, or document text."""

import logging
import sys
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from voiceflow import __version__


def setup_logging(data_dir: Path, level: str) -> None:
    directory = data_dir / "logs"
    directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        directory / "voiceflow.log",
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(level)
    logging.getLogger(__name__).info("VoiceFlow %s starting", __version__)

    def on_crash(kind, error, trace) -> None:
        # The stack only: exception messages can contain user text.
        stack = "".join(traceback.format_tb(trace))
        logging.getLogger(__name__).critical("Unhandled %s\n%s", kind.__name__, stack)
        sys.__excepthook__(kind, error, trace)

    sys.excepthook = on_crash
