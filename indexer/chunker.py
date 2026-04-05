"""
indexer/chunker.py
Разбивка текста на чанки с перекрытием
"""
import re
from typing import List


def chunk_text(
    text: str,
    chunk_size: int = 800,
    overlap: int = 100,
    doc_meta: dict = None,
) -> List[dict]:
    """
    Разбивает текст на чанки по ~chunk_size символов с перекрытием.
    Возвращает список dict с текстом и метаданными.
    """
    doc_meta = doc_meta or {}

    # Очищаем текст
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {2,}", " ", text)
    text = text.strip()

    if not text:
        return []

    chunks = []
    start = 0
    chunk_index = 0

    while start < len(text):
        end = start + chunk_size

        if end < len(text):
            # Пытаемся разбить по концу абзаца или предложения
            break_point = text.rfind("\n", start, end)
            if break_point == -1 or break_point <= start:
                break_point = text.rfind(". ", start, end)
            if break_point != -1 and break_point > start:
                end = break_point + 1

        chunk_text_slice = text[start:end].strip()
        if chunk_text_slice:
            # Исключаем 'text' из doc_meta, чтобы не перезаписывать
            meta = {k: v for k, v in doc_meta.items() if k != "text"}
            chunk = {
                "text": chunk_text_slice,
                "chunk_index": chunk_index,
                **meta,
            }
            # Формируем ID чанка
            doc_id = doc_meta.get("id", "unknown")
            chunk["chunk_id"] = f"{doc_id}_chunk_{chunk_index}"
            chunks.append(chunk)
            chunk_index += 1

        start = end - overlap
        if start >= len(text):
            break

    return chunks
