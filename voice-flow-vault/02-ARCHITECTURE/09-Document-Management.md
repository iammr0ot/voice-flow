
---
type: technical-specification
component: document-management
status: proposed
---

# Document Management

## Storage Strategy

Markdown: document content.

SQLite: metadata, sessions, settings and operation history.

## Document Model

document_id
title
content
created_at
updated_at
revision
file_path

## SQLite Tables

### documents

- id TEXT PRIMARY KEY
- title TEXT NOT NULL
- file_path TEXT
- revision INTEGER
- created_at TEXT
- updated_at TEXT

### sessions

- id TEXT PRIMARY KEY
- mode TEXT
- started_at TEXT
- ended_at TEXT

### operations

- id TEXT PRIMARY KEY
- document_id TEXT
- operation_type TEXT
- before_content TEXT
- after_content TEXT
- revision_before INTEGER
- revision_after INTEGER
- created_at TEXT

### settings

- key TEXT PRIMARY KEY
- value TEXT

### transcripts

- id TEXT PRIMARY KEY
- session_id TEXT
- raw_text TEXT
- cleaned_text TEXT
- created_at TEXT

## Persistence Rules

- Save document changes atomically.
- Use document revision numbers.
- Keep recoverable operation history.
- Maintain backups.
- Prevent accidental overwrites.
- Handle external file modifications.

## Undo / Redo

Use reversible operations.

Each successful operation records its previous and resulting state.

Undo must verify the current revision before restoring a prior state.

## Markdown Compatibility

Support:
- Standard Markdown.
- Headings.
- Lists.
- Code blocks.
- Links.
- Basic formatting.

Avoid silently destroying unsupported Markdown constructs.

## Acceptance Criteria

- Documents survive application restart.
- Failed writes do not corrupt existing files.
- Undo and redo work.
- External file changes are detected.
