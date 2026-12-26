---
type: architecture
status: proposed
---

# VoiceFlow Command Engine

## Purpose

Interpret natural language instructions and
convert them into safe document operations.

## Supported Intent Categories

### DICTATE
Add new written content.

### INSERT
Insert content at a specified location.

### REPLACE
Replace an existing section.

### DELETE
Remove a specified section.

### MOVE
Move a section to another location.

### FORMAT
Apply headings, lists and formatting.

### SUMMARIZE
Summarize the current document.

### UNDO
Reverse the last operation.

### REDO
Reapply a reversed operation.

### QUERY
Answer a question about the document.

## Operation Pipeline

1. Capture command.
2. Transcribe speech.
3. Classify intent.
4. Resolve document references.
5. Generate structured operation.
6. Validate target and operation.
7. Request confirmation when needed.
8. Apply change.
9. Save history.

## Operation Safety

- Never execute ambiguous destructive commands.
- Never discard document content silently.
- Preserve original document versions.
- Keep an operation audit trail.
- Support undo and redo.