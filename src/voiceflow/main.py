import argparse
import sys

from voiceflow import __version__
from voiceflow.core.config import AppConfig
from voiceflow.core.exceptions import VoiceFlowError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voiceflow",
        description="Local-first voice writing assistant.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"VoiceFlow {__version__}",
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--check", action="store_true", help="check this computer and exit"
    )
    action.add_argument(
        "--download-models",
        action="store_true",
        help="download the speech models (needs internet once) and exit",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    # Imported here so --version works without the desktop dependencies.
    try:
        if args.check:
            from voiceflow.diagnostics import check

            return check(AppConfig.load())
        if args.download_models:
            from voiceflow.infrastructure.speech import download_models

            config = AppConfig.load()
            download_models([config.whisper_model, config.whisper_fallback_model])
            print(f"Now install the language model: ollama pull {config.llm_model}")
            return 0
        from voiceflow.ui.app import run

        return run()
    except (VoiceFlowError, ImportError, OSError) as error:
        print(f"VoiceFlow: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
