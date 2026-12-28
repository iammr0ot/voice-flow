import pytest

from voiceflow.domain.models import (
    Document,
    EditingOperation,
    OperationType,
    Transcript,
)


def test_transcript_rejects_confidence_outside_unit_interval() -> None:
    with pytest.raises(ValueError, match="confidence"):
        Transcript(transcript_id="transcript-1", raw_text="hello", confidence=1.1)


def test_document_rejects_negative_revision() -> None:
    with pytest.raises(ValueError, match="revision"):
        Document(document_id="doc-1", title="Note", content="", revision=-1)


def test_operation_requires_ordered_offsets() -> None:
    with pytest.raises(ValueError, match="ordered"):
        EditingOperation(
            operation_id="operation-1",
            operation_type=OperationType.REPLACE,
            start_offset=8,
            end_offset=3,
        )
