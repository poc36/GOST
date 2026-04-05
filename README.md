# 🏗️ ГОСТ/СНиП RAG — Нормативная база знаний

Интеллектуальная система поиска по нормативным документам России (ГОСТ, СНиП, Своды правил, СанПиН) на базе **Gemini AI** + **Pinecone**.

## Стек

| Слой | Технология |
|------|-----------|
| LLM | Gemini 2.0 Flash |
| Embeddings | Gemini text-embedding-004 |
| Vector DB | Pinecone (Serverless) |
| Backend | FastAPI |
| Telegram Bot | python-telegram-bot |
| Источник | docs.cntd.ru (веб-парсинг) |

## Быстрый старт

### 1. Установка зависимостей
```bash
pip install -r requirements.txt
```

### 2. Настройка ключей
Скопируй `.env.example` в `.env` и заполни ключи:
```
GEMINI_API_KEY=...
PINECONE_API_KEY=...       # app.pinecone.io — бесплатный tier
PINECONE_INDEX_NAME=gost-rag
TELEGRAM_BOT_TOKEN=...
BACKEND_URL=http://localhost:8000
```

### 3. Запуск Backend
```bash
# Запускать из папки gost-rag/
uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
```

Открой в браузере: http://localhost:8000

### 4. Запуск Telegram-бота (в отдельном терминале)
```bash
python bot/telegram_bot.py
```

## Добавление документов

### Через веб-интерфейс
- Раздел **«Управление документами»** → вставь URL с docs.cntd.ru или загрузи PDF

### Через Telegram-бот
```
/add https://docs.cntd.ru/document/1200095750
```

### Через API
```bash
# По URL
curl -X POST http://localhost:8000/api/index/url \
  -H "Content-Type: application/json" \
  -d '{"url": "https://docs.cntd.ru/document/1200095750"}'

# PDF файл
curl -X POST http://localhost:8000/api/index/pdf \
  -F "file=@/path/to/gost.pdf"
```

## API Endpoints

| Метод | URL | Описание |
|-------|-----|----------|
| POST | `/api/query` | Задать вопрос |
| POST | `/api/index/url` | Добавить документ по URL |
| POST | `/api/index/pdf` | Загрузить PDF/DOCX |
| GET | `/api/status` | Статистика индекса |
| GET | `/docs` | Swagger UI |

## Структура проекта
```
gost-rag/
├── parser/           # Парсинг docs.cntd.ru и загрузка файлов
├── indexer/          # Chunking, Gemini embeddings, Pinecone
├── rag/              # RAG pipeline (retriever + generator)
├── backend/          # FastAPI backend
├── bot/              # Telegram bot
└── frontend/         # Web UI (HTML/CSS/JS)
```
