"""
parser/cntd_scraper.py
Парсер нормативных документов с docs.cntd.ru
"""
import time
import requests
from bs4 import BeautifulSoup
from typing import Optional
import logging

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}

BASE_URL = "https://docs.cntd.ru"


def get_document_list(category_url: str, max_docs: int = 50) -> list[dict]:
    """
    Получает список документов из категории.
    category_url: например https://docs.cntd.ru/snip
    """
    docs = []
    try:
        resp = requests.get(category_url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        # Ищем ссылки на документы (паттерн /document/XXXXXXXXX)
        links = soup.find_all("a", href=True)
        seen = set()
        for link in links:
            href = link["href"]
            if "/document/" in href:
                full_url = href if href.startswith("http") else BASE_URL + href
                if full_url not in seen:
                    seen.add(full_url)
                    docs.append({
                        "url": full_url,
                        "title": link.get_text(strip=True) or "Без названия",
                    })
                    if len(docs) >= max_docs:
                        break
    except Exception as e:
        logger.error(f"Ошибка при получении списка документов: {e}")
    return docs


def scrape_document(url: str, delay: float = 2.0) -> Optional[dict]:
    """
    Парсит текст одного документа.
    Возвращает dict {id, title, url, text, category} или None.
    """
    time.sleep(delay)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        # Заголовок
        title_tag = (
            soup.find("h1")
            or soup.find("title")
        )
        title = title_tag.get_text(strip=True) if title_tag else url

        # Основной контент документа
        # docs.cntd.ru использует div с классами document-content, content-document, etc.
        content_div = (
            soup.find("div", class_="document-content")
            or soup.find("div", class_="content-document")
            or soup.find("div", id="document")
            or soup.find("article")
            or soup.find("main")
        )

        if content_div:
            # Убираем скрипты и стили
            for tag in content_div.find_all(["script", "style", "nav", "footer"]):
                tag.decompose()
            text = content_div.get_text(separator="\n", strip=True)
        else:
            # Fallback: body
            body = soup.find("body")
            for tag in (body or soup).find_all(["script", "style", "nav", "footer", "header"]):
                tag.decompose()
            text = (body or soup).get_text(separator="\n", strip=True)

        # Минимальная длина — отсеиваем пустые страницы
        if len(text) < 200:
            logger.warning(f"Документ слишком короткий: {url}")
            return None

        doc_id = url.rstrip("/").split("/")[-1]
        return {
            "id": doc_id,
            "title": title,
            "url": url,
            "text": text,
            "category": _detect_category(url, title),
        }

    except Exception as e:
        logger.error(f"Ошибка при парсинге {url}: {e}")
        return None


def _detect_category(url: str, title: str) -> str:
    title_lower = title.lower()
    if "гост" in title_lower:
        return "ГОСТ"
    if "снип" in title_lower or "снiп" in title_lower:
        return "СНиП"
    if " сп " in title_lower or title_lower.startswith("сп "):
        return "Свод правил"
    if "санпин" in title_lower:
        return "СанПиН"
    return "Нормативный документ"


# Предустановленные категории для начального индексирования
CATEGORIES = {
    "snip": f"{BASE_URL}/snip",
    "gost": f"{BASE_URL}/gost",
    "tech_standards": f"{BASE_URL}/techstandards",
}
