"""
rag/retriever.py
Поиск релевантных чанков по Pinecone
"""
import logging
from typing import List, Optional
from indexer.embedder import embed_query
from indexer.pinecone_store import query_index

logger = logging.getLogger(__name__)


def retrieve(
    question: str,
    top_k: int = 5,
    category_filter: Optional[str] = None,
) -> List[dict]:
    """
    Принимает вопрос, создаёт embedding и возвращает top_k релевантных чанков.
    """
    query_emb = embed_query(question)
    filter_dict = None
    if category_filter:
        filter_dict = {"category": {"$eq": category_filter}}
    results = query_index(query_emb, top_k=top_k, filter_dict=filter_dict)
    logger.info(f"Найдено {len(results)} чанков для: '{question[:60]}...'")
    return results
