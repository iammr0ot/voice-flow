
# VoiceFlow - AI Agent Instructions

## Project Identity

VoiceFlow is an open-source, local-first,
AI-powered voice writing assistant.

## Primary Objectives

- Build reliable voice dictation.
- Provide intelligent text cleanup.
- Enable conversational document editing.
- Support local AI inference.
- Maintain modular and extensible architecture.

## Documentation Authority

Read the following before modifying project code:

1. Project vision.
2. Product requirements.
3. Architecture overview.
4. Technology stack.
5. Approved architecture decisions.
6. Relevant feature specifications.

## Engineering Principles

- Prefer simple, modular implementations.
- Keep UI separate from business logic.
- Use provider interfaces for AI services.
- Avoid hard-coded model dependencies.
- Use typed interfaces where practical.
- Write automated tests.
- Handle errors explicitly.
- Preserve user data.
- Never silently overwrite documents.

## AI Processing

- Never assume transcription is correct.
- Preserve the user's intended meaning.
- Distinguish dictation from editing commands.
- Validate structured operations.
- Ask for clarification when intent is ambiguous.

## Privacy

- Local processing is the default.
- Never transmit recordings without explicit user consent.
- Do not log raw audio or private document content unnecessarily.
- Do not include secrets in source control.

## Documentation

- Update relevant documentation when architecture changes.
- Record significant decisions as ADRs.
- Keep raw source material unchanged.
- Do not mark proposed decisions as approved.
- Preserve links between related documentation.

## Development Workflow

1. Inspect existing implementation.
2. Read relevant documentation.
3. Explain the proposed change.
4. Implement a focused change.
5. Add or update tests.
6. Run relevant checks.
7. Update documentation.
8. Summarize changed files and remaining risks.

## Restrictions

- Do not rewrite the architecture without approval.
- Do not introduce unnecessary dependencies.
- Do not remove existing functionality without approval.
- Do not claim tests passed unless they were executed.
- Do not commit generated model files or credentials.
