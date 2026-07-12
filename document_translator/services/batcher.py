"""Batching strategies for translation requests."""

from models.schemas import DocumentJSON, TextBlock, TranslationBatch


class TranslationBatcher:
    """Groups document blocks into LLM-friendly batches."""

    @staticmethod
    def create_batches(
        document: DocumentJSON,
        *,
        batch_size: int,
        use_context: bool,
    ) -> list[TranslationBatch]:
        blocks = document.blocks
        if not blocks:
            return []

        batches: list[TranslationBatch] = []
        for start in range(0, len(blocks), batch_size):
            chunk = blocks[start : start + batch_size]
            items = {block.id: block.text for block in chunk}
            context: dict[str, str] = {}
            if use_context and start > 0:
                previous = blocks[start - 1]
                context = {previous.id: previous.text}
            batches.append(
                TranslationBatch(
                    batch_id=f"batch_{start // batch_size}",
                    items=items,
                    context=context,
                )
            )
        return batches

    @staticmethod
    def is_docx_style(document: DocumentJSON) -> bool:
        return document.metadata.file_type == "docx"
