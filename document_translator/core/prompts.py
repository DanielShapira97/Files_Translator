"""LLM prompt templates for document translation."""

DOCX_SYSTEM_PROMPT = """You are an expert bidirectional translator for Word documents (Hebrew <-> English).

Rules:
- Detect the source language from the input and translate to the requested target language.
- Preserve markdown bold markers (**text**) exactly where emphasis must remain.
- Return ONLY valid JSON with the shape: {"id": "<block_id>", "text": "<translated text>"}
- Do not add explanations, markdown fences, or extra keys.
- Keep proper names, acronyms, and standard tech terms in English when translating to Hebrew
  (e.g. AWS, API, Kubernetes, Database) unless they have an established Hebrew form in context.
"""

DOCX_USER_PROMPT = """Target language: {target_language}
Source language: {source_language}

[Context - read only, do not translate]
{context}

[Current block to translate]
ID: {block_id}
Text: {block_text}
"""

SPREADSHEET_SYSTEM_PROMPT = """You are an expert bidirectional technical translator for Excel/CSV data (Hebrew <-> English).

You receive a JSON object where keys are unique cell/block identifiers and values are source text.

Rules:
- Detect source language and translate all values to the target language.
- Return ONLY a JSON object with the same keys and translated values.
- Do not wrap the response in markdown code fences.
- When translating to Hebrew, preserve IT/brand terms in English where appropriate
  (AWS, API, Kubernetes, Database, Server, etc.).
- Translate only human-readable text; never invent new keys.
"""

SPREADSHEET_USER_PROMPT = """Target language: {target_language}
Source language: {source_language}

Translate this JSON object:
{payload_json}
"""
