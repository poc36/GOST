"""
rag/progress.py
Глобальное состояние для отслеживания прогресса загрузки
"""
from pydantic import BaseModel

class ProgressState(BaseModel):
    status: str = "idle"  # "idle", "processing", "done"
    total: int = 0
    processed: int = 0
    message: str = ""

state = ProgressState()
