"""
rag/pipeline.py
Сборка полного RAG pipeline: вопрос → поиск → генерация
"""
import logging
from typing import Optional
from rag.retriever import retrieve
from rag.generator import generate_answer
from indexer.chunker import chunk_text
from indexer.embedder import embed_texts
from indexer.pinecone_store import upsert_chunks
from rag.progress import state

logger = logging.getLogger(__name__)


def ask(question: str, top_k: int = 5, category_filter: Optional[str] = None) -> dict:
    """
    Основная функция RAG: задать вопрос → получить ответ с источниками.
    """
    logger.info(f"Вопрос: {question}")
    chunks = retrieve(question, top_k=top_k, category_filter=category_filter)
    result = generate_answer(question, chunks)
    result["chunks_used"] = len(chunks)
    return result


def index_document(document: dict) -> dict:
    """
    Индексирует документ (dict из парсера/загрузчика) в Pinecone.
    Возвращает статус.
    """
    if not document or not document.get("text"):
        logger.error("Документ пустой или не содержит текста")
        return {"success": False, "message": "Документ пустой или не содержит текста"}

    doc_meta = {
        "id": document["id"],
        "title": document["title"],
        "url": document["url"],
        "category": document.get("category", "Нормативный документ"),
    }

    logger.info(f"Начало индексации '{document['title']}'. Длина текста: {len(document['text'])} символов.")
    
    state.status = "processing"
    state.message = "Разбивка на чанки..."
    state.total = 0
    state.processed = 0
    
    chunks = chunk_text(document["text"], chunk_size=800, overlap=100, doc_meta=doc_meta)
    if not chunks:
        logger.error("Не удалось разбить документ на чанки")
        return {"success": False, "message": "Не удалось разбить документ на чанки"}

    logger.info(f"Разбито на {len(chunks)} чанков. Создание векторов (Gemini)...")
    
    state.total = len(chunks)
    state.message = "Создание векторов и загрузка..."
    
    texts = [c["text"] for c in chunks]
    embeddings = embed_texts(texts)
    
    # Т.к. мы обновили embed_texts и upsert_chunks, они сами справляются с None/zero
    logger.info(f"Вектора получены. Загрузка в Pinecone ({len(chunks)} чанков)...")
    state.message = "Сохранение в базу знаний..."
    upserted = upsert_chunks(chunks, embeddings)

    logger.info(f"✅ Индексация документа '{document['title']}' завершена: {upserted}/{len(chunks)} чанков.")
    
    state.status = "done"
    state.message = f"Загружено {upserted} чанков"
    return {
        "success": True,
        "message": f"Загружено {upserted} чанков из документа '{document['title']}'",
        "chunks": upserted,
        "doc_title": document["title"],
        "doc_url": document["url"],
    }
