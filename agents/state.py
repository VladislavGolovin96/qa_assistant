"""
agents/state.py — общее состояние системы

AgentState передаётся между всеми агентами через LangGraph.
Каждый агент читает нужные поля и пишет свой результат обратно.
"""

from typing import Annotated, Literal, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    #Вход 
    input: str                    # исходный запрос пользователя
    source_type: Literal["spec", "code", "unknown"]

    #Analyzer
    analyzed_context: dict        # нормализованный контекст

    #TestGen
    test_cases: list              # сгенерированные тест-кейсы

    #Critic
    critic_score: float           # 0.0 – 1.0
    critic_feedback: str          # замечания для TestGen
    iteration: int                # счётчик итераций Critic → TestGen

    #Reporter
    final_report: str             # финальный Markdown/JSON отчёт

    #Мета
    session_id: str
    error: str                    # описание ошибки если что-то пошло не так
    messages: Annotated[list, add_messages]  # история сообщений для LangGraph
