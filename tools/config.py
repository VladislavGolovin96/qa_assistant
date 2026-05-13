"""
tools/config.py — пути и константы
"""

import os
from pathlib import Path

# Пути к хранилищам — переопределяются через env переменные
MEMORY_DB_PATH = Path(os.getenv("MEMORY_DB_PATH", "./data/qa_memory.db"))
CHROMA_PATH    = Path(os.getenv("CHROMA_PATH", "./data/chroma_db"))

# Модель для инференса
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma4:e4b")
OLLAMA_HOST  = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# Ограничения
MAX_FILE_SIZE_BYTES = 100_000
MAX_TEST_CASES      = 20
MAX_SEARCH_RESULTS  = 10
