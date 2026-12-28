import pytest

from voiceflow.core.exceptions import CommandError
from voiceflow.domain.commands import (
    LAST,
    Target,
    command_from_dict,
    parse_command,
)
from voiceflow.domain.models import Intent


@pytest.mark.parametrize(
    ("instruction", "intent", "target"),
    [
        ("Undo.", Intent.UNDO, Target("selection")),
        ("Remove the last paragraph.", Intent.DELETE, Target("paragraph", LAST)),
        ("Delete the second sentence", Intent.DELETE, Target("sentence", 2)),
        ("Rewrite this paragraph formally", Intent.REWRITE, Target("paragraph")),
        ("Replace cat with dog", Intent.REPLACE, Target("text", text="cat")),
        ("Summarize", Intent.SUMMARIZE, Target("document")),
    ],
)
def test_common_commands_parse_without_a_model(instruction, intent, target) -> None:
    command = parse_command(instruction)

    assert command is not None
    assert (command.intent, command.target) == (intent, target)


def test_move_command_resolves_named_destination() -> None:
    command = parse_command("Move this section below the introduction.")

    assert command.intent is Intent.MOVE
    assert command.destination == Target("section", text="introduction")
    assert command.position == "after"


@pytest.mark.parametrize(
    "instruction", ["Change the tone to formal", "Make it sound friendlier"]
)
def test_free_form_requests_are_left_to_the_model(instruction) -> None:
    assert parse_command(instruction) is None


@pytest.mark.parametrize(
    "data",
    [
        "delete everything",
        {"intent": "shutdown"},
        {"intent": "delete", "target": {"kind": "disk"}},
        {"intent": "format", "text": "blink"},
        {"intent": "move", "target": {"kind": "paragraph"}},
    ],
)
def test_invalid_model_output_is_rejected(data) -> None:
    with pytest.raises(CommandError):
        command_from_dict(data)
