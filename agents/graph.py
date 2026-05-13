"""
agents/graph.py — сборка LangGraph графа

Связывает всех агентов в граф с conditional edge
для цикла Critic → TestGen.
"""

from typing import Literal

from langgraph.graph import END, StateGraph

from agents.analyzer import AnalyzerAgent
from agents.critic import CriticAgent
from agents.orchestrator import OrchestratorAgent
from agents.reporter import ReporterAgent
from agents.state import AgentState
from agents.testgen import TestGenAgent

#Инстансы агентов 

orchestrator = OrchestratorAgent()
analyzer     = AnalyzerAgent()
testgen      = TestGenAgent()
critic       = CriticAgent()
reporter     = ReporterAgent()


#Conditional edge

def route_after_critic(state: AgentState) -> Literal["testgen", "reporter"]:
    """
    Если score ниже порога и итераций было меньше 2 — возвращаем в TestGen.
    Иначе — идём в Reporter.
    """
    score = state.get("critic_score", 0.0)
    iteration = state.get("iteration", 0)

    if score < 0.7 and iteration < 2:
        return "testgen"
    return "reporter"


def route_after_orchestrator(state: AgentState) -> Literal["analyzer", "end"]:
    """Если Orchestrator поймал ошибку — завершаем сразу."""
    if state.get("error"):
        return "end"
    return "analyzer"


#Сборка графа 

def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    # Узлы
    graph.add_node("orchestrator", orchestrator)
    graph.add_node("analyzer",     analyzer)
    graph.add_node("testgen",      testgen)
    graph.add_node("critic",       critic)
    graph.add_node("reporter",     reporter)

    # Точка входа
    graph.set_entry_point("orchestrator")

    # Рёбра
    graph.add_conditional_edges(
        "orchestrator",
        route_after_orchestrator,
        {"analyzer": "analyzer", "end": END},
    )
    graph.add_edge("analyzer", "testgen")
    graph.add_edge("testgen",  "critic")
    graph.add_conditional_edges(
        "critic",
        route_after_critic,
        {"testgen": "testgen", "reporter": "reporter"},
    )
    graph.add_edge("reporter", END)

    return graph.compile()


# Скомпилированный граф
qa_graph = build_graph()
