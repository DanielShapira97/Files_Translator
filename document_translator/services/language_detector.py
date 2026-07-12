"""Language detection utilities."""

HEBREW = "he"
ENGLISH = "en"


def contains_hebrew(text: str) -> bool:
    return any("\u0590" <= char <= "\u05EA" for char in text)


def detect_language(text: str) -> str:
    """Detect whether text is primarily Hebrew or English."""
    if contains_hebrew(text):
        return HEBREW
    return ENGLISH


def detect_from_blocks(block_texts: list[str]) -> str:
    """Detect source language from a collection of block texts."""
    combined = " ".join(text for text in block_texts if text.strip())
    if not combined.strip():
        return ENGLISH
    return detect_language(combined)


def infer_target_language(source_language: str) -> str:
    if source_language == HEBREW:
        return ENGLISH
    return HEBREW


def normalize_language_code(language: str | None) -> str | None:
    if language is None:
        return None
    normalized = language.strip().lower()
    if normalized in {HEBREW, "hebrew", "iw"}:
        return HEBREW
    if normalized in {ENGLISH, "english", "en-us", "en-gb"}:
        return ENGLISH
    raise ValueError(f"Unsupported language code: {language}")
