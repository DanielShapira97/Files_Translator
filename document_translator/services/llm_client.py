"""HTTP client for on-prem llm-core completions API."""

from __future__ import annotations

import json
from typing import Any

import httpx

from core.config import Settings
from core.exceptions import LlmCoreError
from core.prompts import DOCX_SYSTEM_PROMPT, DOCX_USER_PROMPT, SPREADSHEET_SYSTEM_PROMPT, SPREADSHEET_USER_PROMPT
from models.schemas import TranslationBatch
from services.merger import TranslationMerger


class LlmCoreClient:
    """Client for POST /api/v1/completions on llm-core."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._base_url = settings.llm_core_url.rstrip("/")

    def translate_docx_block(
        self,
        *,
        block_id: str,
        block_text: str,
        context: dict[str, str],
        source_language: str,
        target_language: str,
        jwt: str | None = None,
    ) -> dict[str, str]:
        context_text = "\n".join(f"{key}: {value}" for key, value in context.items()) if context else "(none)"
        user_prompt = DOCX_USER_PROMPT.format(
            target_language=target_language,
            source_language=source_language,
            context=context_text,
            block_id=block_id,
            block_text=block_text,
        )
        content = self._complete(system_prompt=DOCX_SYSTEM_PROMPT, user_prompt=user_prompt, jwt=jwt)
        return TranslationMerger.parse_llm_content(content)

    def translate_spreadsheet_batch(
        self,
        *,
        batch: TranslationBatch,
        source_language: str,
        target_language: str,
        jwt: str | None = None,
    ) -> dict[str, str]:
        payload_json = json.dumps(batch.items, ensure_ascii=False)
        user_prompt = SPREADSHEET_USER_PROMPT.format(
            target_language=target_language,
            source_language=source_language,
            payload_json=payload_json,
        )
        content = self._complete(system_prompt=SPREADSHEET_SYSTEM_PROMPT, user_prompt=user_prompt, jwt=jwt)
        return TranslationMerger.parse_llm_content(content)

    def _complete(self, *, system_prompt: str, user_prompt: str, jwt: str | None) -> str:
        token = jwt or self._settings.llm_core_jwt
        if not token:
            raise LlmCoreError("Missing JWT for llm-core (Authorization header or LLM_CORE_JWT env)")

        payload = {
            "model": self._settings.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.2,
        }
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

        last_error: Exception | None = None
        for _ in range(self._settings.llm_max_retries + 1):
            try:
                with httpx.Client(timeout=self._settings.llm_timeout_seconds) as client:
                    response = client.post(
                        f"{self._base_url}/api/v1/completions",
                        headers=headers,
                        json=payload,
                    )
                if response.status_code >= 400:
                    raise LlmCoreError(
                        f"llm-core returned {response.status_code}: {response.text[:500]}"
                    )
                return self._extract_content(response.json())
            except LlmCoreError:
                raise
            except Exception as exc:
                last_error = exc

        raise LlmCoreError(f"Failed to call llm-core: {last_error}") from last_error

    @staticmethod
    def _extract_content(response_json: dict[str, Any]) -> str:
        if "choices" in response_json and response_json["choices"]:
            message = response_json["choices"][0].get("message", {})
            content = message.get("content")
            if content:
                return str(content)

        for key in ("content", "text", "output", "completion"):
            if key in response_json and response_json[key]:
                return str(response_json[key])

        if "data" in response_json:
            data = response_json["data"]
            if isinstance(data, dict):
                for key in ("content", "text", "completion"):
                    if key in data:
                        return str(data[key])

        raise LlmCoreError("Unable to extract completion text from llm-core response")

    def health_check(self) -> bool:
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self._base_url}/health")
            return response.status_code < 500
        except Exception:
            try:
                with httpx.Client(timeout=5.0) as client:
                    response = client.get(self._base_url)
                return response.status_code < 500
            except Exception:
                return False
