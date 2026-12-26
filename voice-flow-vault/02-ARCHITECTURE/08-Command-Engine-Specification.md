
---
type: technical-specification
component: command-engine
status: proposed
---

# Voice Command Engine

## Objective

Allow users to edit documents conversationally.

## Supported Intents

DICTATE
INSERT
REPLACE
DELETE
REWRITE
MOVE
FORMAT
SUMMARIZE
QUERY
UNDO
REDO

## Example Commands

"Remove the last paragraph."

"Replace the second sentence with this new sentence."

"Add a heading called Project Requirements."

"Move this section below the introduction."

"Rewrite this paragraph professionally."

"Undo my previous change."

## Command Processing

1. Transcribe the instruction.
2. Determine whether it is a command or dictation.
3. Identify the target document.
4. Retrieve relevant text context.
5. Generate a structured operation.
6. Validate the operation.
7. Request confirmation if necessary.
8. Apply the operation.
9. Record operation history.

## Structured Operation Contract

Every operation must include:

- operation_id
- operation_type
- target_document
- target_revision
- target_range or target_text
- replacement_text
- confidence
- requires_confirmation

## Destructive Operations

Require confirmation when:
- The target is ambiguous.
- Multiple matches exist.
- A large section will be removed.
- The application cannot establish the intended scope.

## External Editing

Use the currently selected text when possible.

Never assume "this paragraph" refers to the same content
after the application focus has changed.

## Acceptance Criteria

- Correctly distinguish dictation from commands.
- Resolve clear targets.
- Reject ambiguous operations.
- Preserve original text.
- Support undo and redo.
