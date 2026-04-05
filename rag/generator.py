"""
rag/generator.py
Генерация ответа через Gemini на основе найденных чанков
"""
import os
import logging
from typing import List
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv(override=True)
logger = logging.getLogger(__name__)

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

MODEL_NAME = "gemini-2.5-flash"

SYSTEM_PROMPT = """Ты — эксперт по нормативным документам России (ГОСТ, СНиП, Своды правил, СанПиН).
Отвечай строго на основе предоставленного контекста из нормативных документов.
Если ответ есть в контексте — процитируй соответствующие нормы точно.
Если информации недостаточно — честно скажи об этом.
Всегда указывай источники (название документа) в конце ответа.
Отвечай на русском языке."""


def generate_answer(question: str, chunks: List[dict]) -> dict:
    """
    Генерирует ответ на вопрос на основе найденных чанков.
    Возвращает dict {answer, sources}.
    """
    if not chunks:
        return {
            "answer": "К сожалению, в базе знаний не найдено релевантных документов по вашему запросу. "
                      "Попробуйте переформулировать вопрос или добавьте нужные документы в базу.",
            "sources": [],
        }

    # Формируем контекст из чанков
    context_parts = []
    for i, chunk in enumerate(chunks, 1):
        context_parts.append(
            f"[Фрагмент {i} из '{chunk['title']}' ({chunk['category']})]\n"
            f"{chunk['text']}\n"
            f"Источник: {chunk['url']}"
        )
    context = "\n\n---\n\n".join(context_parts)

    prompt = f"""{SYSTEM_PROMPT}

КОНТЕКСТ ИЗ НОРМАТИВНЫХ ДОКУМЕНТОВ:
{context}

ВОПРОС: {question}

ОТВЕТ:"""

    try:
        model = genai.GenerativeModel(MODEL_NAME)
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                temperature=0.1,
                max_output_tokens=2048,
            ),
        )
        answer_text = response.text.strip()
    except Exception as e:
        logger.error(f"Ошибка генерации ответа: {e}")
        answer_text = f"Произошла ошибка при генерации ответа: {e}"

    # Уникальные источники
    seen_urls = set()
    sources = []
    for chunk in chunks:
        if chunk["url"] not in seen_urls:
            seen_urls.add(chunk["url"])
            sources.append({
                "title": chunk["title"],
                "url": chunk["url"],
                "category": chunk["category"],
                "score": round(chunk.get("score", 0), 3),
            })

    return {
        "answer": answer_text,
        "sources": sources,
    }
