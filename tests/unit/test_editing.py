import pytest

from voiceflow.core.exceptions import CommandError
from voiceflow.domain.commands import parse_command
from voiceflow.domain.editing import apply_operation, plan
from voiceflow.domain.text import is_faithful, strip_fillers

NOTE = "# Intro\n\nFirst one. Second one.\n\n## Details\n\nLast paragraph."


def run(instruction: str, content: str = NOTE, cursor: int = 0) -> str:
    return apply_operation(content, plan(parse_command(instruction), content, cursor))


def test_delete_last_paragraph_leaves_no_blank_tail() -> None:
    assert run("delete the last paragraph") == (
        "# Intro\n\nFirst one. Second one.\n\n## Details"
    )


def test_replace_sentence_keeps_punctuation() -> None:
    result = run("replace the second sentence with a new idea")

    assert "First one. A new idea.\n" in result


def test_delete_first_sentence_keeps_the_second() -> None:
    assert "# Intro\n\nSecond one.\n" in run("delete the first sentence")


def test_move_section_above_another() -> None:
    moved = run("move the Details section above the Intro section")

    assert moved.startswith("## Details\n\nLast paragraph.\n\n# Intro")


def test_add_heading_at_end() -> None:
    assert run("add a heading called Next", cursor=len(NOTE)).endswith(
        "Last paragraph.\n\n## Next"
    )


def test_ambiguous_target_is_refused() -> None:
    with pytest.raises(CommandError, match="2 times"):
        run("delete the word one")


def test_delete_requires_confirmation() -> None:
    operation = plan(parse_command("delete the last sentence"), NOTE, 0)

    assert operation.requires_confirmation


def test_stale_operation_is_not_applied() -> None:
    operation = plan(parse_command("delete the last paragraph"), NOTE, 0)

    with pytest.raises(CommandError, match="changed"):
        apply_operation(NOTE.upper(), operation)


def test_fillers_are_removed_without_touching_real_words() -> None:
    assert strip_fillers("Um, the umbrella is, uh, here.") == "The umbrella is, here."


def test_cleanup_that_loses_content_needs_review() -> None:
    original = "the release is planned for friday after the security review finishes"

    assert not is_faithful(original, "Release Friday.")
    assert is_faithful(original, original.capitalize() + ".")
