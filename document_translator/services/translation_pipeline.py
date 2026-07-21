"""Translation pipeline orchestrating parse, LLM, and build."""

from __future__ import annotations

import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from core.config import Settings
from handlers.factory import HandlerFactory
from models.schemas import DocumentJSON, DocumentMetadata
from services.batcher import TranslationBatcher
from services.file_storage import LocalFileStorage
from services.language_detector import detect_from_blocks, infer_target_language, normalize_language_code
from services.llm_client import LlmCoreClient
from services.merger import TranslationMerger


@dataclass
class TranslationResult:
    job_id: str
    output_path: Path
    download_url: str
    file_id: str
    metadata: DocumentMetadata


class TranslationPipeline:
    """End-to-end document translation workflow."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._storage = LocalFileStorage(settings)
        self._llm = LlmCoreClient(settings)

    def translate_document(
        self,
        file_path: Path,
        *,
        target_language: str | None = None,
        jwt: str | None = None,
    ) -> TranslationResult:
        handler = HandlerFactory.get_handler(file_path)
        document = handler.parse(file_path)
        document = self._apply_language_metadata(document, target_language)

        translated = self._translate_blocks(document, jwt=jwt)
        output_name = f"translated_{file_path.name}"
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / output_name
            handler.build(file_path, translated, output_path)
            file_id, download_url = self._storage.publish(output_path, output_name)

        job_id = str(uuid.uuid4())
        return TranslationResult(
            job_id=job_id,
            output_path=self._storage.get_file_path(file_id).path,
            download_url=download_url,
            file_id=file_id,
            metadata=translated.metadata,
        )

    def _apply_language_metadata(self, document: DocumentJSON, target_language: str | None) -> DocumentJSON:
        source = detect_from_blocks([block.text for block in document.blocks])
        target = normalize_language_code(target_language) if target_language else infer_target_language(source)
        metadata = document.metadata.model_copy(
            update={
                "source_language": source,
                "target_language": target,
                "block_count": len(document.blocks),
            }
        )
        return document.model_copy(update={"metadata": metadata})

    def _translate_blocks(self, document: DocumentJSON, *, jwt: str | None) -> DocumentJSON:
        if not document.blocks:
            return document

        use_paragraph_context = TranslationBatcher.uses_paragraph_context(document)
        batch_size = self._settings.docx_batch_size if use_paragraph_context else self._settings.spreadsheet_batch_size
        batches = TranslationBatcher.create_batches(
            document,
            batch_size=batch_size,
            use_context=use_paragraph_context,
        )

        translated_document = document
        source_language = document.metadata.source_language or "en"
        target_language = document.metadata.target_language or "he"

        for batch in batches:
            if use_paragraph_context and len(batch.items) == 1:
                block_id, block_text = next(iter(batch.items.items()))
                updates = self._llm.translate_docx_block(
                    block_id=block_id,
                    block_text=block_text,
                    context=batch.context,
                    source_language=source_language,
                    target_language=target_language,
                    jwt=jwt,
                )
            else:
                updates = self._llm.translate_spreadsheet_batch(
                    batch=batch,
                    source_language=source_language,
                    target_language=target_language,
                    jwt=jwt,
                )
            translated_document = TranslationMerger.apply_patch(translated_document, updates)

        return translated_document

    @property
    def storage(self) -> LocalFileStorage:
        return self._storage

    @property
    def llm_client(self) -> LlmCoreClient:
        return self._llm
