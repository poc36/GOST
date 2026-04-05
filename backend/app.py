"""
backend/app.py
FastAPI backend для RAG системы ГОСТ/СНиП
"""
import os
import sys
import logging
from pathlib import Path

# Добавляем корень проекта в путь
root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
import tempfile
from dotenv import load_dotenv

load_dotenv(override=True)

from rag.pipeline import ask, index_document
from rag.progress import state as progress_state
from parser.cntd_scraper import scrape_document
from parser.pdf_loader import load_file
from indexer.pinecone_store import get_index_stats

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="ГОСТ/СНиП RAG API",
    description="API для поиска по нормативным документам",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Раздача статики frontend
frontend_dir = root_dir / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")


# ─── Schemas ───────────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    question: str
    top_k: int = 5
    category: Optional[str] = None  # "ГОСТ", "СНиП", "Свод правил", "СанПиН"


class IndexUrlRequest(BaseModel):
    url: str


# ─── Routes ────────────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    index_path = frontend_dir / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "ГОСТ/СНиП RAG API v1.0", "docs": "/docs"}


@app.post("/api/query")
async def query(req: QueryRequest):
    """Задать вопрос и получить ответ с источниками."""
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Вопрос не может быть пустым")
    try:
        result = ask(req.question, top_k=req.top_k, category_filter=req.category)
        return result
    except Exception as e:
        logger.error(f"Ошибка обработки вопроса: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/index/url")
async def index_url(req: IndexUrlRequest, background_tasks: BackgroundTasks):
    """Добавить документ по URL с docs.cntd.ru."""
    if not req.url.strip():
        raise HTTPException(status_code=400, detail="URL не может быть пустым")
    try:
        doc = scrape_document(req.url)
        if not doc:
            raise HTTPException(status_code=422, detail="Не удалось получить текст документа")
        
        background_tasks.add_task(index_document, doc)
        return {"success": True, "message": "Индексация запущена в фоновом режиме", "doc_title": doc["title"]}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка индексации URL {req.url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/index/pdf")
async def index_pdf(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    """Загрузить и проиндексировать PDF или DOCX файл."""
    allowed_ext = {".pdf", ".docx", ".doc"}
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed_ext:
        raise HTTPException(status_code=400, detail=f"Неподдерживаемый формат. Нужен: {allowed_ext}")
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        doc = load_file(tmp_path)
        os.unlink(tmp_path)
        if not doc:
            raise HTTPException(status_code=422, detail="Не удалось прочитать файл")
        doc["title"] = file.filename
        doc["id"] = file.filename.replace(" ", "_").replace(".", "_")
        background_tasks.add_task(index_document, doc)
        return {"success": True, "message": "Индексация запущена в фоновом режиме", "doc_title": doc["title"]}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Ошибка загрузки файла: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/status")
async def status():
    """Статистика индекса Pinecone."""
    try:
        stats = get_index_stats()
        return stats
    except Exception as e:
        logger.error(f"Ошибка получения статистики: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/progress")
async def progress():
    """Возвращает текущий прогресс загрузки документа."""
    return progress_state.dict()


@app.get("/api/health")
async def health():
    return {"status": "ok"}
