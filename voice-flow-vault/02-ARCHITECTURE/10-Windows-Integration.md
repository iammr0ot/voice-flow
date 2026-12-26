
---
type: technical-specification
component: windows-integration
status: proposed
---

# Windows Integration

## Objective

Allow VoiceFlow to work across Windows applications.

## Supported Environments

- Windows 10
- Windows 11
- Microsoft Word
- Notepad
- Browsers
- VS Code
- Other applications exposing editable text

## Global Hotkeys

Use Windows RegisterHotKey through pywin32.

Initial shortcuts:

Ctrl + Alt + Space:
Start/stop voice dictation.

Ctrl + Alt + E:
Start voice editing mode.

Ctrl + Alt + Z:
Undo last VoiceFlow operation where supported.

Escape:
Cancel current recording or operation.

Shortcuts must be configurable.

## Foreground Application Detection

Identify:
- Foreground window.
- Process name.
- Window title.
- Active application.
- Whether the target is elevated.
- Whether text interaction is supported.

Never collect unnecessary window information.

## External Editing Strategies

### Strategy 1: Windows UI Automation

Preferred for applications exposing editable text controls.

Use UI Automation to:
- Identify editable controls.
- Read selected text when supported.
- Determine supported editing operations.
- Apply text changes when supported.

### Strategy 2: Clipboard Integration

Fallback for ordinary text editors.

Workflow:

1. Capture current application.
2. Preserve clipboard contents where possible.
3. Copy selected text.
4. Retrieve selected text.
5. Process the requested modification.
6. Restore clipboard contents.
7. Insert approved text.
8. Verify the resulting content when possible.

Clipboard restoration must be reliable and must account for
multiple clipboard formats.

### Strategy 3: Controlled Keyboard Simulation

Use Windows SendInput for supported applications.

Never use blind keystroke sequences for destructive operations.

## External Editing Modes

### Insert

Insert cleaned text at the cursor.

### Replace Selection

Replace currently selected text.

### Rewrite Selection

Retrieve selected text, generate a revised version,
show a preview and apply the replacement.

### Delete Selection

Delete only after confirming the intended selection.

### Document Commands

Operations requiring access to the entire document
must not be assumed to work in every external application.

## Focus Management

The original target application and selection must be tracked.

If focus changes unexpectedly:
- Cancel the operation.
- Do not paste into another application.
- Ask the user to retry.

## Unsupported Applications

If UI Automation and clipboard access cannot safely
establish the target, report that the operation is unsupported.

## Acceptance Criteria

- Global shortcuts work while VoiceFlow is minimized.
- Dictation can insert text into supported applications.
- Selection replacement works in supported editors.
- Focus changes do not cause accidental insertion.
- Clipboard contents are preserved where possible.
- Unsupported applications fail safely.
