import argparse

from voiceflow import __version__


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
    return parser


def main(argv: list[str] | None = None) -> int:
    build_parser().parse_args(argv)
    print("VoiceFlow core scaffold is ready; desktop features are not implemented yet.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
