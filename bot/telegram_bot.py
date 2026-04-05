"""
bot/telegram_bot.py
Telegram бот для ГОСТ/СНиП RAG системы
"""
import os
import sys
import logging
from pathlib import Path

root_dir = Path(__file__).parent.parent
sys.path.insert(0, str(root_dir))

from dotenv import load_dotenv
load_dotenv(override=True)

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    filters, ContextTypes, CallbackQueryHandler,
)
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8001")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# ─── Хелперы ───────────────────────────────────────────────────────────────────

def call_api(endpoint: str, method: str = "GET", data: dict = None) -> dict:
    try:
        url = f"{BACKEND_URL}{endpoint}"
        if method == "POST":
            resp = requests.post(url, json=data, timeout=60)
        else:
            resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.error(f"API error {endpoint}: {e}")
        return None


def format_answer(result: dict) -> str:
    """Форматирует ответ RAG для Telegram."""
    if not result:
        return "❌ *Сервис временно недоступен.*\nБэкенд не отвечает. Пожалуйста, проверьте статус сервера."

    answer = result.get("answer", "Ответ не получен")
    sources = result.get("sources", [])

    text = f"✨ *Ответ:*\n\n{answer}"

    if sources:
        text += "\n\n📚 *Источники:*"
        for i, src in enumerate(sources[:3], 1):
            title = src.get("title", "Документ")[:60]
            url = src.get("url", "")
            # Убираем file:// для красоты в ТГ
            clean_url = url if url.startswith("http") else None
            
            if clean_url:
                text += f"\n{i}. [{title}]({clean_url})"
            else:
                text += f"\n{i}. 📄 {title} (локальный файл)"

    return text


# ─── Handlers ──────────────────────────────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📚 Помощь", callback_data="help")],
        [InlineKeyboardButton("📊 Статистика базы", callback_data="status")],
    ]
    await update.message.reply_text(
        "🏗️ *ГОСТ / СНиП RAG*\n\n"
        "Я помогу найти информацию в нормативных документах:\n"
        "• ГОСТ\n• СНиП\n• Своды правил\n• СанПиН\n\n"
        "Просто задай вопрос, и я найду ответ в базе знаний!",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Команды бота:*\n\n"
        "💬 Просто напиши вопрос — получишь ответ из нормативных документов\n\n"
        "/ask `<вопрос>` — задать вопрос\n"
        "/add `<url>` — добавить документ с docs.cntd.ru\n"
        "/status — статистика базы знаний\n"
        "/help — эта справка\n\n"
        "💡 *Примеры вопросов:*\n"
        "• Каковы требования к пожарной безопасности высотных зданий?\n"
        "• Какие нормы освещённости рабочих мест?\n"
        "• Минимальная ширина лестничного пролёта по СНиП?",
        parse_mode="Markdown",
    )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = await update.message.reply_text("⏳ Получаю статистику...")
    result = call_api("/api/status")
    if result:
        text = (
            f"📊 *База знаний:*\n\n"
            f"📄 Документов (чанков): `{result.get('total_vectors', 0)}`\n"
            f"🗄 Индекс: `{result.get('index_name', 'gost-rag')}`\n"
            f"📐 Размерность: `{result.get('dimension', 768)}`"
        )
    else:
        text = "❌ Не удалось получить статистику."
    await msg.edit_text(text, parse_mode="Markdown")


async def add_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if not args:
        await update.message.reply_text(
            "📎 Укажи URL документа:\n`/add https://docs.cntd.ru/document/XXXXXXXXX`",
            parse_mode="Markdown",
        )
        return
    url = args[0]
    if "docs.cntd.ru" not in url:
        await update.message.reply_text("⚠️ Поддерживаются только URL с docs.cntd.ru")
        return

    msg = await update.message.reply_text(f"⏳ Индексирую документ...\n`{url}`", parse_mode="Markdown")
    result = call_api("/api/index/url", method="POST", data={"url": url})
    if result and result.get("success"):
        text = (
            f"✅ *Документ добавлен!*\n\n"
            f"📄 {result.get('doc_title', url)}\n"
            f"🔢 Чанков: `{result.get('chunks', 0)}`"
        )
    else:
        msg_text = result.get("message", "Ошибка") if result else "Сервис недоступен"
        text = f"❌ Ошибка: {msg_text}"
    await msg.edit_text(text, parse_mode="Markdown")


async def ask_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    question = " ".join(context.args) if context.args else ""
    if not question:
        await update.message.reply_text(
            "❓ Укажи вопрос:\n`/ask Каковы требования к освещению?`",
            parse_mode="Markdown",
        )
        return
    await _answer_question(update, question)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    question = update.message.text.strip()
    if not question:
        return
    await _answer_question(update, question)


async def _answer_question(update: Update, question: str):
    msg = await update.message.reply_text(
        f"🔍 Ищу в базе нормативных документов...\n_«{question[:80]}»_",
        parse_mode="Markdown",
    )
    result = call_api("/api/query", method="POST", data={"question": question})
    text = format_answer(result)
    # Telegram ограничение 4096 символов
    if len(text) > 4000:
        text = text[:3990] + "...\n\n_(ответ сокращён)_"
    try:
        await msg.edit_text(text, parse_mode="Markdown", disable_web_page_preview=True)
    except Exception:
        await msg.edit_text(text, disable_web_page_preview=True)


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "help":
        await query.message.reply_text(
            "📖 Просто напиши вопрос по нормативным документам!\n\n"
            "Например: _Какие требования к пожарным выходам в торговых центрах?_",
            parse_mode="Markdown",
        )
    elif query.data == "status":
        result = call_api("/api/status")
        if result:
            text = f"📊 Чанков в базе: *{result.get('total_vectors', 0)}*"
        else:
            text = "❌ Сервис недоступен"
        await query.message.reply_text(text, parse_mode="Markdown")


# ─── Main ──────────────────────────────────────────────────────────────────────

def main():
    if not BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN не задан в .env")

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("add", add_command))
    app.add_handler(CommandHandler("ask", ask_command))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("🤖 Telegram бот запущен...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
