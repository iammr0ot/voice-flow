from dataclasses import dataclass

from voiceflow.core.exceptions import CommandError
from voiceflow.core.interfaces import LLMProvider
from voiceflow.domain.commands import Command, Target, parse_command
from voiceflow.domain.editing import Span, plan, resolve
from voiceflow.domain.models import EditingOperation, Intent


@dataclass(frozen=True, slots=True)
class Outcome:
    """Exactly one of operation, answer, or history is set."""

    operation: EditingOperation | None = None
    answer: str | None = None
    history: Intent | None = None  # UNDO or REDO


class CommandService:
    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    def interpret(self, instruction: str) -> Command:
        if not instruction.strip():
            raise CommandError("No command was heard.")
        return parse_command(instruction) or self._llm.parse_command(instruction)

    def handle(
        self,
        instruction: str,
        content: str,
        cursor: int,
        selection: Span | None = None,
        document_id: str | None = None,
        revision: int | None = None,
    ) -> Outcome:
        command = self.interpret(instruction)
        if command.intent in {Intent.UNDO, Intent.REDO}:
            return Outcome(history=command.intent)

        has_selection = selection is not None and selection[0] < selection[1]
        generated = None
        if command.intent in {Intent.SUMMARIZE, Intent.QUERY}:
            target = command.target
            if target.kind == "selection" and not has_selection:
                target = Target("document")
            start, end = resolve(content, target, cursor, selection)
            if not content[start:end].strip():
                raise CommandError("There is no text to read.")
            return Outcome(
                answer=self._llm.transform(command.text, content[start:end])
            )
        if command.intent is Intent.REWRITE:
            target = command.target
            if target.kind == "selection" and not has_selection:
                target = Target("paragraph")
            start, end = resolve(content, target, cursor, selection)
            if not content[start:end].strip():
                raise CommandError("There is no text to rewrite.")
            generated = self._llm.transform(command.text, content[start:end])

        return Outcome(
            operation=plan(
                command,
                content,
                cursor,
                selection,
                document_id,
                revision,
                generated,
            )
        )
