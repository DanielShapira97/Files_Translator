"""Merge translated LLM output back into document models."""

from __future__ import annotations

import json
import re
from typing import Any

from models.schemas import BlockTextUpdate, DocumentJSON, TextBlock


class TranslationMerger:
    """Applies translation patches to document blocks."""

    @staticmethod
    def parse_llm_content(raw_content: str) -> dict[str, str]:
        content = raw_content.strip()
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        if not content:
            return {}

        try:
            parsed = json.loads(content)
        except json.JSONDecodeError:
            single = TranslationMerger._parse_single_block_json(content)
            if single:
                return {single["id"]: single["text"]}
            dict_match = TranslationMerger._parse_dict_from_text(content)
            return dict_match

        if isinstance(parsed, dict):
            if "id" in parsed and "text" in parsed:
                return {str(parsed["id"]): str(parsed["text"])}
            return {str(key): str(value) for key, value in parsed.items()}
        return {}

    @staticmethod
    def _parse_single_block_json(content: str) -> dict[str, str] | None:
        try:
            parsed = json.loads(content)
            if isinstance(parsed, dict) and "id" in parsed and "text" in parsed:
                return {"id": str(parsed["id"]), "text": str(parsed["text"])}
        except json.JSONDecodeError:
            match = re.search(r'"text"\s*:\s*"(.*)"\s*\}?$', content, re.DOTALL)
            if not match:
                return None
            extracted = match.group(1)
            id_match = re.search(r'"id"\s*:\s*"([^"]+)"', content)
            if not id_match:
                return None
            return {"id": id_match.group(1), "text": extracted.replace('\\"', '"')}
        return None

    @staticmethod
    def _parse_dict_from_text(content: str) -> dict[str, str]:
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if not match:
            return {}
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return {str(key): str(value) for key, value in parsed.items()}
        except json.JSONDecodeError:
            return {}
        return {}

    @classmethod
    def apply_patch(cls, document: DocumentJSON, updates: dict[str, str]) -> DocumentJSON:
        patched_blocks: list[TextBlock] = []
        for block in document.blocks:
            new_text = updates.get(block.id, block.text)
            patched_blocks.append(block.model_copy(update={"text": new_text}))
        return document.model_copy(update={"blocks": patched_blocks})

    @classmethod
    def apply_block_updates(cls, document: DocumentJSON, updates: list[BlockTextUpdate]) -> DocumentJSON:
        patch = {update.id: update.text for update in updates}
        return cls.apply_patch(document, patch)

    @staticmethod
    def block_to_translated_dict(block: TextBlock) -> dict[str, Any]:
        data = block.to_block_dict()
        data["translated_text"] = block.text
        return data
