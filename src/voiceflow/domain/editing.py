"""Resolve command targets in Markdown and apply validated edits.

The model never chooses character offsets. Targets are resolved here, so an
unclear or ambiguous request fails instead of touching the wrong text.
"""

import re
from dataclasses import dataclass
from uuid import uuid4

from voiceflow.core.exceptions import CommandError
from voiceflow.domain.commands import LAST, PREVIOUS, THIS, Command, Target
from voiceflow.domain.models import EditingOperation, Intent, OperationType
from voiceflow.domain.text import join_for_insert

Span = tuple[int, int]
_LARGE_DELETE = 200
_SELECT_FIRST = "Select the text first, or name a sentence or paragraph."


@dataclass(frozen=True, slots=True)
class Block:
    kind: str  # heading, paragraph, or code
    start: int
    end: int  # excludes the trailing newline
    level: int = 0


def blocks(content: str) -> list[Block]:
    result: list[Block] = []
    start: int | None = None
    end = 0
    fence = ""
    offset = 0

    def close(kind: str) -> None:
        nonlocal start
        if start is not None:
            result.append(Block(kind, start, end))
            start = None

    for line in content.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        stripped = body.lstrip()
        line_end = offset + len(body)
        if fence:
            end = line_end
            if stripped.startswith(fence):
                fence = ""
                close("code")
        elif stripped.startswith(("```", "~~~")):
            close("paragraph")
            fence, start, end = stripped[:3], offset, line_end
        elif heading := re.match(r"(#{1,6})\s", stripped):
            close("paragraph")
            result.append(Block("heading", offset, line_end, len(heading.group(1))))
        elif not stripped:
            close("paragraph")
        else:
            if start is None:
                start = offset
            end = line_end
        offset += len(line)
    close("code" if fence else "paragraph")
    return result


_ABBREVIATIONS = ("e.g.", "i.e.", "mr.", "mrs.", "ms.", "dr.", "vs.", "etc.")


def _sentences(content: str) -> list[Span]:
    spans: list[Span] = []
    for block in blocks(content):
        if block.kind != "paragraph":
            continue
        start = block.start
        chunk = content[block.start : block.end]
        for mark in re.finditer(r"[.!?]+[\"')\]]*(?=\s|$)", chunk):
            end = block.start + mark.end()
            if content[start:end].lower().endswith(_ABBREVIATIONS):
                continue
            spans.append((start, end))
            start = end
            while start < block.end and content[start].isspace():
                start += 1
        if start < block.end:
            spans.append((start, block.end))
    return spans


def _pick(spans: list[Span], ordinal: int, cursor: int, kind: str) -> Span:
    if not spans:
        raise CommandError(f"There is no {kind} to work with.")
    if ordinal > 0:
        if ordinal > len(spans):
            raise CommandError(f"There are only {len(spans)} {kind}s.")
        return spans[ordinal - 1]
    if ordinal == LAST:
        return spans[-1]
    if ordinal == PREVIOUS:
        before = [span for span in spans if span[1] <= cursor]
        if not before:
            raise CommandError(f"There is no previous {kind}.")
        return before[-1]
    for span in spans:
        if span[0] <= cursor <= span[1]:
            return span
    before = [span for span in spans if span[1] < cursor]
    return before[-1] if before else spans[0]


def _sections(content: str) -> list[tuple[str, Span]]:
    all_blocks = blocks(content)
    headings = [block for block in all_blocks if block.kind == "heading"]
    result = []
    for index, heading in enumerate(headings):
        end = next(
            (
                other.start
                for other in headings[index + 1 :]
                if other.level <= heading.level
            ),
            len(content),
        )
        name = content[heading.start : heading.end].lstrip().lstrip("#").strip()
        result.append((name, (heading.start, len(content[:end].rstrip()))))
    return result


def resolve(
    content: str, target: Target, cursor: int, selection: Span | None = None
) -> Span:
    """Return the character span a target refers to, or raise CommandError."""
    cursor = max(0, min(cursor, len(content)))
    has_selection = selection is not None and selection[0] < selection[1]
    if target.kind == "selection":
        if not has_selection:
            raise CommandError(_SELECT_FIRST)
        return selection
    if target.kind == "document":
        return 0, len(content)
    if target.kind == "cursor":
        return cursor, cursor
    if target.kind == "start":
        return 0, 0
    if target.kind == "end":
        return len(content), len(content)
    if target.kind == "text":
        if not target.text.strip():
            raise CommandError("No text was named.")
        pattern = re.escape(target.text)
        if target.text[0].isalnum():
            pattern = r"(?<!\w)" + pattern
        if target.text[-1].isalnum():
            pattern += r"(?!\w)"
        found = [m.span() for m in re.finditer(pattern, content, re.IGNORECASE)]
        if has_selection:
            found = [
                s for s in found if selection[0] <= s[0] and s[1] <= selection[1]
            ]
        if not found:
            raise CommandError(f'Could not find "{target.text}".')
        if len(found) > 1:
            raise CommandError(
                f'"{target.text}" appears {len(found)} times. '
                "Select the one you mean and try again."
            )
        return found[0]
    if target.kind == "section":
        sections = _sections(content)
        if target.text:
            wanted = target.text.casefold().strip()
            matches = [span for name, span in sections if name.casefold() == wanted]
            if len(matches) != 1:
                problem = "More than one" if matches else "No"
                raise CommandError(f'{problem} section is called "{target.text}".')
            return matches[0]
        if target.ordinal == THIS:
            containing = [s for _, s in sections if s[0] <= cursor <= s[1]]
            if not containing:
                raise CommandError("The cursor is not inside a section.")
            return containing[-1]  # innermost
        return _pick([span for _, span in sections], target.ordinal, cursor, "section")
    if target.kind == "sentence":
        return _pick(_sentences(content), target.ordinal, cursor, "sentence")
    if target.kind == "paragraph":
        spans = [(b.start, b.end) for b in blocks(content) if b.kind != "heading"]
        return _pick(spans, target.ordinal, cursor, "paragraph")
    raise CommandError("That target is not supported.")


def _insert_block(content: str, offset: int, block: str) -> str:
    """Return the text to splice at offset so block is separated by blank lines."""
    before, after = content[:offset], content[offset:]
    if before:
        block = "\n" * (2 - min(2, len(before) - len(before.rstrip("\n")))) + block
    if after:
        block += "\n" * (2 - min(2, len(after) - len(after.lstrip("\n"))))
    return block


def _expand_for_removal(content: str, start: int, end: int) -> Span:
    """Also take the whitespace that would be left behind by removing a span."""
    whole_block = (start == 0 or content[start - 1] == "\n") and (
        end == len(content) or content[end] == "\n"
    )
    if whole_block:
        while end < len(content) and content[end] == "\n":
            end += 1
        if end == len(content):
            while start > 0 and content[start - 1] == "\n":
                start -= 1
        return start, end
    trailing = end
    while trailing < len(content) and content[trailing] in " \t":
        trailing += 1
    if trailing > end and trailing < len(content) and content[trailing] != "\n":
        return start, trailing
    while start > 0 and content[start - 1] in " \t":
        start -= 1
    return start, end


def _apply_style(text: str, style: str) -> str:
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    if style == "heading":
        return "## " + " ".join(lines).lstrip("# ").rstrip(".")
    if style in {"bullets", "numbered"}:
        if len(lines) == 1:
            lines = re.split(r"(?<=[.!?])\s+", lines[0])
        lines = [re.sub(r"^(?:[-*+]|\d+\.)\s+", "", line) for line in lines]
        return "\n".join(
            f"- {line}" if style == "bullets" else f"{number}. {line}"
            for number, line in enumerate(lines, 1)
        )
    if style == "quote":
        return "\n".join(f"> {line}" for line in text.strip().splitlines())
    if style == "code":
        return f"```\n{text.strip()}\n```"
    mark = "**" if style == "bold" else "*"
    return f"{mark}{text.strip()}{mark}"


def plan(
    command: Command,
    content: str,
    cursor: int,
    selection: Span | None = None,
    document_id: str | None = None,
    revision: int | None = None,
    generated: str | None = None,
) -> EditingOperation:
    """Turn a command into an operation. `generated` is model output for REWRITE."""
    target = command.target
    has_selection = selection is not None and selection[0] < selection[1]
    if target.kind == "selection" and not has_selection:
        if command.intent not in {Intent.REWRITE, Intent.FORMAT}:
            raise CommandError(_SELECT_FIRST)
        target = Target("paragraph")

    start, end = resolve(content, target, cursor, selection)
    confirm = command.confidence < 0.8
    destination_offset = None
    replacement: str | None = None

    if command.intent is Intent.DELETE:
        kind = OperationType.DELETE
        start, end = _expand_for_removal(content, start, end)
        replacement = ""
        confirm = True
    elif command.intent is Intent.REPLACE:
        kind = OperationType.REPLACE
        if not command.text.strip():
            raise CommandError("There is no replacement text.")
        replacement = command.text
        old = content[start:end]
        if old[-1:] in ".!?" and replacement[-1:] not in ".!?":
            replacement += old[-1]
        if old[:1].isupper():
            replacement = replacement[:1].upper() + replacement[1:]
        confirm = confirm or end - start > _LARGE_DELETE
    elif command.intent is Intent.REWRITE:
        kind = OperationType.REPLACE
        if not generated or not generated.strip():
            raise CommandError("The rewrite came back empty. Nothing was changed.")
        replacement = generated.strip()
        confirm = True
    elif command.intent is Intent.INSERT:
        kind = OperationType.INSERT
        if not command.text.strip():
            raise CommandError("There is nothing to insert.")
        end = start  # INSERT never removes text
        if command.text.startswith("#"):
            line_end = content.find("\n", start)
            if start and content[start - 1] != "\n":
                start = end = len(content) if line_end < 0 else line_end
            replacement = _insert_block(content, start, command.text)
        elif target.kind in {"start", "end"}:
            replacement = _insert_block(content, start, command.text)
        else:
            replacement = join_for_insert(content[:start], content[end:], command.text)
    elif command.intent is Intent.FORMAT:
        kind = OperationType.FORMAT
        replacement = _apply_style(content[start:end], command.text)
        if command.text in {"heading", "bullets", "numbered", "quote", "code"}:
            # Block styles need their own lines even when applied to one sentence.
            rest = content[:start] + content[end:]
            replacement = _insert_block(rest, start, replacement)
    elif command.intent is Intent.MOVE:
        kind = OperationType.MOVE
        if command.destination is None:
            raise CommandError("Say where to move the text.")
        other_start, other_end = resolve(content, command.destination, cursor)
        destination_offset = (
            other_start if command.position == "before" else other_end
        )
        start, end = _expand_for_removal(content, start, end)
        if start < destination_offset < end:
            raise CommandError("Text cannot be moved inside itself.")
        confirm = True
    else:
        raise CommandError("That command does not edit the document.")

    if start == end and kind is not OperationType.INSERT:
        raise CommandError("The target is empty.")
    return EditingOperation(
        operation_id=str(uuid4()),
        operation_type=kind,
        target_text=content[start:end],
        replacement_text=replacement,
        start_offset=start,
        end_offset=end,
        requires_confirmation=confirm,
        document_id=document_id,
        target_revision=revision,
        destination_offset=destination_offset,
        confidence=command.confidence,
    )


def apply_operation(content: str, operation: EditingOperation) -> str:
    """Apply an operation, refusing if the document no longer matches it."""
    start, end = operation.start_offset, operation.end_offset
    if start is None or end is None or end > len(content):
        raise CommandError("The edit does not fit this document.")
    expected = operation.target_text
    if expected is not None and content[start:end] != expected:
        raise CommandError("The text changed before the edit could be applied.")

    if operation.operation_type is OperationType.MOVE:
        destination = operation.destination_offset
        if destination is None or destination > len(content):
            raise CommandError("The move destination is invalid.")
        if start < destination < end:
            raise CommandError("Text cannot be moved inside itself.")
        piece = content[start:end].strip("\n")
        rest = content[:start] + content[end:]
        if destination >= end:
            destination -= end - start
        return rest[:destination] + _insert_block(rest, destination, piece) + rest[
            destination:
        ]

    if operation.replacement_text is None:
        raise CommandError("The edit has no replacement.")
    return content[:start] + operation.replacement_text + content[end:]
