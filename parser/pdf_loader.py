"""
parser/pdf_loader.py
Загрузка локальных PDF и DOCX файлов
"""
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def load_pdf(file_path: str) -> Optional[dict]:
    """Загружает PDF через pdfplumber (или fitz как fallback) и возвращает dict документа."""
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        
        text = "\n".join(text_parts).strip()
        
        # Если pdfplumber не вытащил текст (например, скан), пробуем fitz
        if len(text) < 100:
            logger.info("pdfplumber не вытащил достаточно текста, пробуем fitz...")
            import fitz
            doc = fitz.open(file_path)
            text_parts = [page.get_text() for page in doc]
            doc.close()
            text = "\n".join(text_parts).strip()

        if len(text) < 100:
            logger.warning(f"PDF слишком короткий или не распознан: {file_path}")
            return None

        filename = os.path.basename(file_path)
        return {
            "id": filename.replace(" ", "_").replace(".", "_"),
            "title": filename,
            "url": f"file://{file_path}",
            "text": text,
            "category": _detect_category(filename),
        }
    except Exception as e:
        logger.error(f"Ошибка при загрузке PDF {file_path}: {e}")
        return None


def load_docx(file_path: str) -> Optional[dict]:
    """Загружает DOCX через python-docx."""
    try:
        from docx import Document
        doc = Document(file_path)
        text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        if len(text) < 100:
            return None
        filename = os.path.basename(file_path)
        return {
            "id": filename.replace(" ", "_").replace(".", "_"),
            "title": filename,
            "url": f"file://{file_path}",
            "text": text,
            "category": _detect_category(filename),
        }
    except Exception as e:
        logger.error(f"Ошибка при загрузке DOCX {file_path}: {e}")
        return None


def load_file(file_path: str) -> Optional[dict]:
    """Автоопределение формата и загрузка файла."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return load_pdf(file_path)
    elif ext in (".docx", ".doc"):
        return load_docx(file_path)
    else:
        logger.error(f"Неподдерживаемый формат файла: {ext}")
        return None


def _detect_category(filename: str) -> str:
    fn = filename.lower()
    if "гост" in fn or "gost" in fn:
        return "ГОСТ"
    if "снип" in fn or "snip" in fn:
        return "СНиП"
    if fn.startswith("сп") or fn.startswith("sp"):
        return "Свод правил"
    if "санпин" in fn or "sanpin" in fn:
        return "СанПиН"
    return "Нормативный документ"
