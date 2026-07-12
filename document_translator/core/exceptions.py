"""Application-specific exceptions."""


class DocumentTranslatorError(Exception):
    """Base exception for the document translator service."""


class UnsupportedFormatError(DocumentTranslatorError):
    """Raised when the uploaded file extension has no registered handler."""


class ParseError(DocumentTranslatorError):
    """Raised when a document cannot be parsed."""


class BuildError(DocumentTranslatorError):
    """Raised when a translated document cannot be rebuilt."""


class TranslationError(DocumentTranslatorError):
    """Raised when the LLM translation step fails."""


class LlmCoreError(TranslationError):
    """Raised when llm-core returns an error or unreachable."""


class JobNotFoundError(DocumentTranslatorError):
    """Raised when a job or file ID does not exist."""
