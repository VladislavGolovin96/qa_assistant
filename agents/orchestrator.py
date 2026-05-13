"""
agents/orchestrator.py — Orchestrator агент

Принимает входной запрос, определяет source_type,
инициализирует AgentState и управляет флоу.
"""

import re
import uuid

from agents.base import BaseAgent
from agents.state import AgentState


class OrchestratorAgent(BaseAgent):
    name = "orchestrator"

    # Паттерны для определения source_type
    CODE_PATTERNS = [
    # Java — модификаторы доступа и ключевые слова класса
    r"\bpublic\s+(class|interface|void|static)\b",
    # Python — определение функции
    r"\bdef\s+\w+\s*\(",
    # JavaScript — объявление функции
    r"\bfunction\s+\w+\s*\(",
    # JavaScript — константа через const
    r"\bconst\s+\w+\s*=",
    # Java — импорт с точечной нотацией и точкой с запятой
    r"\bimport\s+[\w.]+\s*;",
    # Python — импорт через from ... import
    r"\bfrom\s+\w+\s+import\b",
    # Java / JavaScript — условие с круглыми и фигурными скобками
    r"\bif\s*\(.*\)\s*\{",
    # Java / JavaScript — return с точкой с запятой
    r"\breturn\s+.+;",
    # Python — выброс исключения через raise
    r"\braise\s+\w+",
    # Python — условие с двоеточием в конце строки
    r"\bif\s+\w+.*:\s*$",
    # Python — аннотация возвращаемого типа через ->
    r"->\s*\w+",
    # Python — аннотации типов параметров (str, int, dict и др.)
    r":\s*(str|int|dict|list|bool|float)\b",
]

    def run(self, state: AgentState) -> dict:
        input_text = state.get("input", "").strip()

        if not input_text:
            return {"error": "Пустой входной запрос", "source_type": "unknown"}

        source_type = self._detect_source_type(input_text)
        session_id = state.get("session_id") or str(uuid.uuid4())

        self.logger.log(
            event="orchestrator_init",
            trace_id=session_id,
            source_type=source_type,
            input_length=len(input_text),
        )

        return {
            "source_type": source_type,
            "session_id": session_id,
            "iteration": 0,
            "critic_score": 0.0,
            "critic_feedback": "",
            "test_cases": [],
            "analyzed_context": {},
            "final_report": "",
            "error": "",
        }

    def _detect_source_type(self, text: str) -> str:
        code_hits = sum(
            1 for p in self.CODE_PATTERNS
            if re.search(p, text)
        )
        # Если 2+ совпадения — скорее всего код
        return "code" if code_hits >= 2 else "spec"
