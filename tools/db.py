"""
tools/db.py — работа с SQLite

Отвечает только за хранение истории сессий и тест-кейсов.
Никакой бизнес-логики здесь нет.
"""

import sqlite3
from contextlib import contextmanager

from tools.config import MEMORY_DB_PATH


def init_db() -> None:
    """Создаёт таблицы если их нет. Безопасно вызывать несколько раз."""
    MEMORY_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with get_db_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id              TEXT PRIMARY KEY,
                timestamp       DATETIME DEFAULT CURRENT_TIMESTAMP,
                source_type     TEXT,
                input_preview   TEXT,
                critic_score    REAL,
                iteration_count INTEGER,
                model           TEXT
            );

            CREATE TABLE IF NOT EXISTS test_cases_history (
                id          TEXT PRIMARY KEY,
                session_id  TEXT REFERENCES sessions(id),
                title       TEXT,
                type        TEXT,
                priority    TEXT
            );
        """)


@contextmanager
def get_db_connection():
    """Контекстный менеджер для соединения с SQLite."""
    MEMORY_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(MEMORY_DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def save_session(session_id: str, source_type: str, input_preview: str,
                 critic_score: float, iteration_count: int, model: str) -> None:
    """Сохраняет запись о сессии."""
    with get_db_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO sessions "
            "(id, source_type, input_preview, critic_score, iteration_count, model) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (session_id, source_type, input_preview[:200],
             critic_score, iteration_count, model),
        )


def save_test_cases_to_db(session_id: str, test_cases: list) -> int:
    """Сохраняет тест-кейсы сессии. Возвращает число сохранённых записей."""
    saved = 0
    with get_db_connection() as conn:
        for tc in test_cases:
            try:
                conn.execute(
                    "INSERT OR IGNORE INTO test_cases_history "
                    "(id, session_id, title, type, priority) VALUES (?, ?, ?, ?, ?)",
                    (tc.get("id"), session_id, tc.get("title"),
                     tc.get("type"), tc.get("priority")),
                )
                saved += 1
            except Exception:
                continue
    return saved


def get_recent_sessions(n: int = 5) -> list[dict]:
    """Возвращает последние N сессий."""
    with get_db_connection() as conn:
        rows = conn.execute(
            "SELECT id, timestamp, source_type, input_preview, "
            "critic_score, iteration_count FROM sessions "
            "ORDER BY timestamp DESC LIMIT ?",
            (n,),
        ).fetchall()
    return [dict(row) for row in rows]
