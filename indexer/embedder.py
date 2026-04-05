"""
indexer/embedder.py
Gemini Embeddings для текстов
"""
import os
import time
import logging
from typing import List
import google.generativeai as genai
from dotenv import load_dotenv
from rag.progress import state

load_dotenv(override=True)
logger = logging.getLogger(__name__)

EMBEDDING_MODEL = "models/gemini-embedding-001"
EMBEDDING_DIM = 3072  # gemini-embedding-001 возвращает 3072-dim

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))


def embed_texts(texts: List[str], batch_size: int = 20) -> List[List[float]]:
    """
    Создаёт embeddings для списка текстов батчами.
    Возвращает список векторов той же длины, что и входной список текстов.
    Для неудачных батчей возвращает None (которые нужно отфильтровать позже).
    """
    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        success = False
        for attempt in range(3):  # 3 попытки
            try:
                result = genai.embed_content(
                    model=EMBEDDING_MODEL,
                    content=batch,
                    task_type="RETRIEVAL_DOCUMENT",
                )
                embeddings = result["embedding"]
                
                # Приводим к списку векторов
                if len(batch) == 1:
                    if isinstance(embeddings[0], float):
                        embeddings = [embeddings]
                
                all_embeddings.extend(embeddings)
                logger.info(f"Получено {len(embeddings)} embeddings (батч {i // batch_size + 1})")
                state.processed += len(batch)
                success = True
                break
            except Exception as e:
                logger.error(f"Попытка {attempt+1} для батча {i} провалена: {e}")
                time.sleep(10 * (attempt + 1))  # Ждем 10-20-30 секунд из-за лимитов Gemini
        
        if not success:
            logger.error(f"Батч {i} провален после всех попыток. Возвращаем None.")
            all_embeddings.extend([None] * len(batch))
            
        time.sleep(2)  # Базовая пауза между батчами для Free Tier
    return all_embeddings


def embed_query(query: str) -> List[float]:
    """Создаёт embedding для поискового запроса."""
    try:
        result = genai.embed_content(
            model=EMBEDDING_MODEL,
            content=query,
            task_type="RETRIEVAL_QUERY",
        )
        emb = result["embedding"]
        return emb if isinstance(emb[0], float) else emb[0]
    except Exception as e:
        logger.error(f"Ошибка embedding запроса: {e}")
        return [0.0] * EMBEDDING_DIM
