"""Voice command model, rule-based parser, and validation of model output."""

import re
from dataclasses import dataclass

from voiceflow.core.exceptions import CommandError
from voiceflow.domain.models import Intent

THIS, LAST, PREVIOUS = 0, -1, -2

TARGET_KINDS = {
    "selection",
    "sentence",
    "paragraph",
    "section",
    "text",
    "document",
    "cursor",
    "start",
    "end",
}
FORMAT_STYLES = {"heading", "bullets", "numbered", "quote", "bold", "italic", "code"}


@dataclass(frozen=True, slots=True)
class Target:
    kind: str = "selection"
    ordinal: int = THIS  # THIS, LAST, PREVIOUS, or a 1-based position
    text: str = ""  # literal text, or a section heading name


@dataclass(frozen=True, slots=True)
class Command:
    intent: Intent
    target: Target = Target()
    text: str = ""  # new content, format style, instruction, or question
    destination: Target | None = None
    position: str = "after"  # for MOVE: before or after the destination
    confidence: float = 1.0


_ORDINALS = {
    "current": THIS,
    "last": LAST,
    "final": LAST,
    "previous": PREVIOUS,
    "first": 1,
    "second": 2,
    "third": 3,
    "fourth": 4,
    "fifth": 5,
    "sixth": 6,
    "seventh": 7,
    "eighth": 8,
    "ninth": 9,
    "tenth": 10,
}
_STYLE_WORDS = {
    "heading": "heading",
    "title": "heading",
    "bullet list": "bullets",
    "bulleted list": "bullets",
    "bullets": "bullets",
    "numbered list": "numbered",
    "quote": "quote",
    "block quote": "quote",
    "bold": "bold",
    "italic": "italic",
    "italics": "italic",
    "code": "code",
    "code block": "code",
}

_UNIT = re.compile(
    r"(?:(?:the|this|that|my) )?"
    rf"(?:(?P<which>{'|'.join(_ORDINALS)}|\d+(?:st|nd|rd|th)) )?"
    r"(?P<kind>sentence|paragraph|section|selection|selected text|document)",
    re.IGNORECASE,
)
_NAMED_SECTION = re.compile(
    r"(?:the )?(?:section|heading) (?:called |named |titled )?(?P<name>.+)"
    r"|the (?P<name2>.+?) section",
    re.IGNORECASE,
)


def _strip_instruction(instruction: str) -> str:
    text = instruction.strip().rstrip(".!?").strip()
    return re.sub(r"^(?:please|okay|ok)[, ]+", "", text, flags=re.IGNORECASE)


def parse_target(phrase: str) -> Target | None:
    phrase = phrase.strip().strip(",")
    if phrase.lower() in {"this", "that", "it", "this text", "that text"}:
        return Target("selection")
    quoted = re.fullmatch(r"(?:the (?:word|words|phrase) )?[\"“](.+)[\"”]", phrase)
    if quoted:
        return Target("text", text=quoted.group(1))
    worded = re.fullmatch(r"the (?:word|words|phrase) (.+)", phrase, re.IGNORECASE)
    if worded:
        return Target("text", text=worded.group(1))
    unit = _UNIT.fullmatch(phrase)
    if unit:
        kind = unit["kind"].lower().replace("selected text", "selection")
        which = (unit["which"] or "current").lower()
        ordinal = _ORDINALS.get(which)
        if ordinal is None:
            ordinal = int(which[:-2])
        return Target(kind, ordinal)
    named = _NAMED_SECTION.fullmatch(phrase)
    if named:
        return Target("section", text=named["name"] or named["name2"])
    return None


def parse_command(instruction: str) -> Command | None:
    """Parse common commands without a model. None means "ask the model"."""
    text = _strip_instruction(instruction)

    def match(pattern: str) -> re.Match[str] | None:
        return re.fullmatch(pattern, text, re.IGNORECASE | re.DOTALL)

    history = match(r"(undo|redo)(?: that| this| the last change| my last change)?")
    if history:
        return Command(Intent(history.group(1).lower()))

    heading = match(r"(?:add|insert) (?:a )?heading (?:called |named |titled )?(.+)")
    if heading:
        return Command(Intent.INSERT, Target("cursor"), f"## {heading.group(1)}")

    placed = match(
        r"(?:add|insert|append) (.+?) (?:at|to) the (end|start|beginning)"
        r"(?: of the (?:document|note))?"
    )
    if placed:
        kind = "end" if placed.group(2).lower() == "end" else "start"
        return Command(Intent.INSERT, Target(kind), placed.group(1))

    delete = match(r"(?:delete|remove|erase) (.+)")
    if delete:
        target = parse_target(delete.group(1))
        return Command(Intent.DELETE, target) if target else None

    replace = match(r"(replace|change) (.+?) (?:with|to) (.+)")
    if replace:
        verb, old, new = replace.group(1).lower(), replace.group(2), replace.group(3)
        target = parse_target(old)
        if target is None:
            # "change the tone to formal" is a rewrite, not a literal replacement.
            if verb == "change" and re.match(r"(?i)(the )?(tone|style|voice)\b", old):
                return None
            target = Target("text", text=old)
        return Command(Intent.REPLACE, target, new)

    move = match(r"move (.+?) (above|before|below|after|under) (.+)")
    if move:
        source = parse_target(move.group(1))
        destination = parse_target(move.group(3))
        if destination is None:
            name = re.sub(r"(?i)^the ", "", move.group(3))
            destination = Target("section", text=name)
        if source is None:
            return None
        before = move.group(2).lower() in {"above", "before"}
        return Command(
            Intent.MOVE,
            source,
            destination=destination,
            position="before" if before else "after",
        )

    formatted = match(
        r"(?:make|format|turn) (.+?) (?:into |as )?(?:a |an )?"
        rf"({'|'.join(sorted(_STYLE_WORDS, key=len, reverse=True))})"
    )
    if formatted:
        target = parse_target(formatted.group(1))
        if target:
            return Command(
                Intent.FORMAT, target, _STYLE_WORDS[formatted.group(2).lower()]
            )

    rewrite = match(r"(?:rewrite|rephrase|improve|polish|shorten|expand)(?: (.+))?")
    if rewrite:
        rest = rewrite.group(1) or "this"
        # Units come first so "this paragraph" is not read as just "this".
        unit = _UNIT.pattern.replace("?P<which>", "?:").replace("?P<kind>", "?:")
        found = re.match(rf"({unit}|this|that|it)\b", rest, re.IGNORECASE)
        target = parse_target(found.group(1)) if found else Target("selection")
        return Command(Intent.REWRITE, target or Target("selection"), text)

    if match(r"summari[sz]e\b.*"):
        rest = text.split(maxsplit=1)
        target = parse_target(rest[1]) if len(rest) > 1 else None
        return Command(Intent.SUMMARIZE, target or Target("document"), text)

    if match(r"(?:what|how|who|when|where|why|does|is there)\b.+"):
        return Command(Intent.QUERY, Target("document"), text)

    return None


def _target_from_dict(data: object) -> Target:
    if not isinstance(data, dict):
        raise CommandError("The model returned an invalid command target.")
    kind = data.get("kind", "selection")
    ordinal = data.get("ordinal", THIS)
    text = data.get("text") or ""
    if (
        kind not in TARGET_KINDS
        or not isinstance(ordinal, int)
        or ordinal < PREVIOUS
        or not isinstance(text, str)
    ):
        raise CommandError("The model returned an invalid command target.")
    return Target(kind, ordinal, text)


def command_from_dict(data: object) -> Command:
    """Validate untrusted model JSON into a Command."""
    if not isinstance(data, dict):
        raise CommandError("The model did not return a command.")
    try:
        intent = Intent(data.get("intent"))
    except ValueError as error:
        raise CommandError("The command was not understood.") from error
    text = data.get("text") or ""
    confidence = data.get("confidence", 0.5)
    position = data.get("position") or "after"
    if (
        intent is Intent.DICTATE
        or not isinstance(text, str)
        or not isinstance(confidence, int | float)
        or position not in {"before", "after"}
    ):
        raise CommandError("The command was not understood.")
    if intent is Intent.FORMAT and text not in FORMAT_STYLES:
        raise CommandError("That format is not supported.")
    destination = data.get("destination")
    if intent is Intent.MOVE and not destination:
        raise CommandError("Say where to move the text.")
    return Command(
        intent,
        _target_from_dict(data.get("target") or {}),
        text,
        _target_from_dict(destination) if destination else None,
        position,
        max(0.0, min(1.0, float(confidence))),
    )
