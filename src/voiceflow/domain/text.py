"""Rule-based transcript cleanup and checks on model output."""

import re

# "er" and "like" are left alone: both are often meaningful.
_FILLERS = re.compile(r"(?<![\w'-])(?:u+m+|u+h+|e+r+m+|h+m{2,})(?![\w'-])[,.]?", re.I)


def strip_fillers(text: str) -> str:
    cleaned = _FILLERS.sub("", text)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r" +([,.!?;:])", r"\1", cleaned).strip(" \t,")
    if cleaned and text.lstrip()[:1].isupper():
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def is_faithful(original: str, cleaned: str) -> bool:
    """False when cleanup changed enough that the user should review it."""
    before = re.findall(r"[\w']+", original.lower())
    after = re.findall(r"[\w']+", cleaned.lower())
    if not after:
        return False
    if len(before) < 6:
        return len(after) <= len(before) + 3
    kept = sum(word in set(before) for word in after) / len(after)
    return kept >= 0.7 and 0.6 <= len(after) / len(before) <= 1.4


def join_for_insert(before: str, after: str, text: str) -> str:
    """Add the spaces needed to insert text between before and after."""
    if before and not before[-1].isspace() and before[-1] not in "([{\"'":
        if text[:1] not in ",.!?;:":
            text = " " + text
    if after and not after[0].isspace() and after[0] not in ",.!?;:)]}":
        text += " "
    return text
