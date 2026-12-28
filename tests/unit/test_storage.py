import pytest

from voiceflow.application.editing import EditingService
from voiceflow.core.exceptions import ConflictError
from voiceflow.domain.commands import parse_command
from voiceflow.domain.editing import plan
from voiceflow.infrastructure.storage import Storage


def delete_last_sentence(storage, editing, document_id) -> None:
    document = storage.get(document_id)
    editing.execute(
        plan(
            parse_command("delete the last sentence"),
            document.content,
            0,
            document_id=document_id,
            revision=document.revision,
        )
    )


def test_undo_and_redo_survive_restart(tmp_path) -> None:
    storage = Storage(tmp_path)
    document = storage.create("Note", "One. Two.")
    delete_last_sentence(storage, EditingService(storage), document.document_id)
    storage.close()

    storage = Storage(tmp_path)
    editing = EditingService(storage)
    assert editing.undo(document.document_id)
    assert storage.get(document.document_id).content == "One. Two."
    assert editing.redo(document.document_id)
    assert storage.get(document.document_id).content == "One."
    storage.close()


def test_external_change_is_not_overwritten(tmp_path) -> None:
    storage = Storage(tmp_path)
    document = storage.create("Note", "Original.")
    document.file_path.write_text("Edited elsewhere.", encoding="utf-8")
    document.content = "Mine."

    with pytest.raises(ConflictError):
        storage.save(document)
    assert document.file_path.read_text(encoding="utf-8") == "Edited elsewhere."
    storage.close()


def test_undo_refuses_to_discard_later_typing(tmp_path) -> None:
    storage = Storage(tmp_path)
    editing = EditingService(storage)
    document_id = storage.create("Note", "One. Two.").document_id
    delete_last_sentence(storage, editing, document_id)
    document = storage.get(document_id)
    document.content += " Typed."
    storage.save(document)

    with pytest.raises(ConflictError):
        editing.undo(document_id)
    storage.close()
