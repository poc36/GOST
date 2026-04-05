"""
indexer/pinecone_store.py
Работа с Pinecone — хранение и поиск векторов
"""
import os
import logging
from typing import List, Optional
from pinecone import Pinecone, ServerlessSpec
from dotenv import load_dotenv

load_dotenv(override=True)
logger = logging.getLogger(__name__)

INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "gost-rag")
DIMENSION = 3072  # gemini-embedding-001


def get_pinecone_index():
    """Возвращает (создаёт при необходимости) Pinecone индекс."""
    pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
    existing = [idx.name for idx in pc.list_indexes()]
    if INDEX_NAME not in existing:
        logger.info(f"Создание нового индекса Pinecone: {INDEX_NAME}")
        pc.create_index(
            name=INDEX_NAME,
            dimension=DIMENSION,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
        )
    return pc.Index(INDEX_NAME)


def upsert_chunks(chunks: List[dict], embeddings: List[List[float]]) -> int:
    """
    Загружает чанки с embedding в Pinecone.
    Возвращает количество успешно загруженных.
    """
    index = get_pinecone_index()
    vectors = []
    for chunk, emb in zip(chunks, embeddings):
        if emb is None:
            logger.warning(f"Пропуск чанка {chunk['chunk_id']} - нет вектора")
            continue
            
        # Проверка на нулевой вектор
        if all(v == 0 for v in emb):
            logger.warning(f"Пропуск чанка {chunk['chunk_id']} - нулевой вектор")
            continue
            
        meta = {
            "text": chunk["text"][:3000],  # Pinecone limit на metadata
            "title": chunk.get("title", "")[:200],
            "url": chunk.get("url", ""),
            "category": chunk.get("category", ""),
            "chunk_index": chunk.get("chunk_index", 0),
            "doc_id": chunk.get("id", ""),
        }
        vectors.append({
            "id": chunk["chunk_id"],
            "values": emb,
            "metadata": meta,
        })

    # Pinecone рекомендует батчи по 100
    batch_size = 100
    upserted = 0
    for i in range(0, len(vectors), batch_size):
        batch = vectors[i:i + batch_size]
        try:
            index.upsert(vectors=batch)
            upserted += len(batch)
            logger.info(f"Загружено {upserted}/{len(vectors)} векторов")
        except Exception as e:
            logger.error(f"Ошибка upsert батча {i}: {e}")
    return upserted


def query_index(
    query_embedding: List[float],
    top_k: int = 5,
    filter_dict: Optional[dict] = None,
) -> List[dict]:
    """
    Поиск top_k ближайших чанков.
    Возвращает список dict с текстом и метаданными.
    """
    index = get_pinecone_index()
    try:
        result = index.query(
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True,
            filter=filter_dict,
        )
        matches = []
        for match in result.matches:
            matches.append({
                "score": match.score,
                "text": match.metadata.get("text", ""),
                "title": match.metadata.get("title", ""),
                "url": match.metadata.get("url", ""),
                "category": match.metadata.get("category", ""),
                "doc_id": match.metadata.get("doc_id", ""),
                "chunk_id": match.id,
            })
        return matches
    except Exception as e:
        logger.error(f"Ошибка запроса к Pinecone: {e}")
        return []


def get_index_stats() -> dict:
    """Возвращает статистику индекса."""
    try:
        index = get_pinecone_index()
        stats = index.describe_index_stats()
        return {
            "total_vectors": stats.total_vector_count,
            "dimension": stats.dimension,
            "index_name": INDEX_NAME,
        }
    except Exception as e:
        logger.error(f"Ошибка получения статистики: {e}")
        return {"total_vectors": 0, "dimension": DIMENSION, "index_name": INDEX_NAME}
