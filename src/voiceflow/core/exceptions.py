class VoiceFlowError(Exception):
    """Base exception for expected application errors."""


class ConfigurationError(VoiceFlowError, ValueError):
    """Raised when application configuration is invalid."""


class ProviderError(VoiceFlowError):
    """Raised when an external or local provider fails."""


class DocumentNotFoundError(VoiceFlowError, LookupError):
    """Raised when a requested document does not exist."""


class StorageError(VoiceFlowError):
    """Raised when a document cannot be read or written."""


class ConflictError(StorageError):
    """Raised when a document changed since the caller last read it."""


class AudioError(VoiceFlowError):
    """Raised when recording fails or produces nothing usable."""


class CommandError(VoiceFlowError):
    """Raised when a voice command is unclear or cannot be applied safely."""


class ExternalEditorError(VoiceFlowError):
    """Raised when another application cannot be edited safely."""
