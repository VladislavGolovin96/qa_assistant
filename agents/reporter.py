"""
agents/reporter.py — Reporter агент

Форматирует финальный отчёт. Не изменяет тест-кейсы.
Сохраняет результаты в память через tools.
"""

from datetime import datetime, timezone

from agents.base import BaseAgent
from agents.state import AgentState
from tools.config import OLLAMA_MODEL
from tools.db import save_session
from tools.tools import save_test_cases

TYPE_RU = {
    "positive": "Позитивный",
    "negative": "Негативный",
    "edge": "Граничный",
}


class ReporterAgent(BaseAgent):
    name = "reporter"

    def run(self, state: AgentState) -> dict:
        test_cases = state.get("test_cases", [])
        critic_score = state.get("critic_score", 0.0)
        critic_feedback = state.get("critic_feedback", "")
        source_type = state.get("source_type", "unknown")
        iteration = state.get("iteration", 1)
        session_id = state.get("session_id", "")

        report = self._build_report(
            test_cases, critic_score, critic_feedback,
            source_type, iteration,
        )

        self._persist(state, test_cases, critic_score, iteration, session_id)

        self.logger.log(
            event="reporter_done",
            trace_id=session_id,
            test_cases_count=len(test_cases),
            critic_score=critic_score,
        )

        return {"final_report": report}

    def _build_report(self, test_cases: list, critic_score: float,
                      critic_feedback: str, source_type: str,
                      iteration: int) -> str:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        total = len(test_cases)
        source_ru = "Спецификация" if source_type == "spec" else "Код"

        type_counts = {t: 0 for t in ("positive", "negative", "edge")}
        for tc in test_cases:
            t = tc.get("type", "")
            if t in type_counts:
                type_counts[t] += 1

        lines = ["# Отчёт по тест-кейсам", ""]

        # Предупреждение о качестве
        if critic_score < 0.7:
            lines += [
                "⚠️ **Предупреждение о качестве**",
                f"Оценка покрытия: {critic_score:.2f} / 1.0 — ниже порога (0.7).",
                f"Выявленные пробелы: {critic_feedback or 'см. раздел замечаний'}",
                "",
            ]

        # Метаданные
        lines += [
            f"**Источник:** {source_ru}  ",
            f"**Сгенерировано:** {now}  ",
            f"**Модель:** {OLLAMA_MODEL}  ",
            f"**Оценка покрытия:** {critic_score:.2f} / 1.0  ",
            f"**Всего тест-кейсов:** {total}  ",
            f"**Итераций:** {iteration}  ",
            "",
            "---",
            "",
        ]

        # Краткая статистика по типам
        stats = " | ".join(
            f"{TYPE_RU.get(t, t)}: {c}"
            for t, c in type_counts.items()
            if c > 0
        )
        if stats:
            lines += [f"**Распределение:** {stats}", "", "---", ""]

        # Тест-кейсы
        lines.append("## Тест-кейсы")
        lines.append("")

        for tc in test_cases:
            tc_id = tc.get("id", "")
            title = tc.get("title", "")
            tc_type = TYPE_RU.get(tc.get("type", ""), tc.get("type", ""))
            preconditions = tc.get("preconditions", "—")
            steps = tc.get("steps", [])
            expected = tc.get("expected_result", "")
            tags = tc.get("tags", [])

            lines += [
                f"**[{tc_id}]** {title}",
                "",
                f"**Тип:** {tc_type}  ",
                f"**Предусловия:** {preconditions}  ",
                "",
                "**Шаги:**",
            ] + [
                f"{i+1}. {s}" for i, s in enumerate(steps)
            ] + [
                "",
                f"**Ожидаемый результат:** {expected}  ",
            ]

            if tags:
                lines.append(
                    "**Теги:** " + " ".join(f"`{t}`" for t in tags)
                )

            lines += ["", "---", ""]

        # Замечания по качеству — только если были итерации или низкий score
        if iteration > 1 or (critic_score < 0.7 and critic_feedback):
            lines += [
                "## Замечания по качеству",
                "",
                critic_feedback or "Дополнительных замечаний нет.",
                "",
            ]

        return "\n".join(lines)

    def _persist(self, state: AgentState, test_cases: list,
                 critic_score: float, iteration: int, session_id: str) -> None:
        try:
            save_session(
                session_id=session_id,
                source_type=state.get("source_type", "unknown"),
                input_preview=state.get("input", "")[:200],
                critic_score=critic_score,
                iteration_count=iteration,
                model=OLLAMA_MODEL,
            )
            save_test_cases.invoke({
                "session_id": session_id,
                "test_cases": test_cases,
            })
        except Exception as e:
            self.logger.log(
                event="reporter_persist_error",
                trace_id=session_id,
                error=str(e),
            )