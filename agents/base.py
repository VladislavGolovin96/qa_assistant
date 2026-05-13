"""
agents/base.py — базовый класс агента
"""

import json
import re
import time
import os
from pathlib import Path
from abc import ABC, abstractmethod

from langchain_ollama import ChatOllama
from langfuse import get_client

from agents.state import AgentState
from observability.logger import AgentLogger
from tools.config import OLLAMA_HOST, OLLAMA_MODEL
from langchain_openai import ChatOpenAI

langfuse = get_client()


class BaseAgent(ABC):
    name: str = "base"

    def __init__(self):
        self.llm = ChatOllama(
            model=OLLAMA_MODEL,
            base_url=OLLAMA_HOST,
            temperature=0.1,
            num_predict=8192, 
            num_ctx=8192,
        )
        self.logger = AgentLogger(self.name)
    # self.llm = ChatOpenAI(
    #         model="nvidia/nemotron-3-super-120b-a12b:free",
    #         base_url="https://openrouter.ai/api/v1",
    #         api_key=os.getenv("OPEN_ROUTER_KEY"),
    #         temperature=0.1,
    #         max_tokens=9000,
    #         default_headers={
    #             "HTTP-Referer": "http://localhost:8000",  
    #             "X-Title": "QA Assistant",                
    #         },
    #     )

    def _load_soul(self) -> str:
        path = Path(f"soul/{self.name}.md")
        try:
            return path.read_text(encoding="utf-8") if path.exists() else ""
        except Exception:
            return ""

    def _load_skills(self) -> str:
        skill_dir = Path(f"skills")
        if not skill_dir.exists():
            return ""
        # Загружаем скиллы релевантные для этого агента
        skill_map = {
            "analyzer":     ["parse_code.md", "parse_spec.md"],
            "testgen":      ["generate_test_cases.md"],
            "critic":       ["eval_coverage.md"],
            "reporter":     ["report.md"],
            "orchestrator": [],
        }
        files = skill_map.get(self.name, [])
        parts = []
        for filename in files:
            p = skill_dir / filename
            if p.exists():
                try:
                    parts.append(p.read_text(encoding="utf-8"))
                except Exception:
                    pass
        return "\n\n---\n\n".join(parts)

    def build_system_prompt(self, base_prompt: str) -> str:
        soul = self._load_soul()
        skills = self._load_skills()
        parts = [p for p in [soul, skills, base_prompt] if p.strip()]
        return "\n\n---\n\n".join(parts)

    @abstractmethod
    def run(self, state: AgentState) -> dict:
        ...

    def call_llm(self, system: str, prompt: str,
                 trace_id: str) -> tuple[str, float]:
        from langchain_core.messages import HumanMessage, SystemMessage

        start = time.time()
        response = self.llm.invoke([
            SystemMessage(content=system),
            HumanMessage(content=prompt),
        ])
        elapsed = round(time.time() - start, 2)

        try:
            with langfuse.start_as_current_observation(
                as_type="generation",
                name=self.name,
                model=OLLAMA_MODEL,
                input=[
                    {"role": "system", "content": system[:300]},
                    {"role": "user", "content": prompt[:300]},
                ],
            ) as generation:
                generation.update(
                    output=response.content[:300],
                    metadata={
                        "trace_id": trace_id,
                        "duration_seconds": elapsed,
                    },
                )
        except Exception:
            pass  # observability не должна ломать пайплайн

        self.logger.log_llm_call(
            trace_id=trace_id,
            input_preview=prompt[:150],
            output_preview=response.content[:150],
            duration=elapsed,
            tokens={},
        )

        return response.content, elapsed

    def parse_json(self, text: str) -> dict | list | None:
        clean = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("`").strip()
        try:
            return json.loads(clean)
        except json.JSONDecodeError:
            match = re.search(r"(\{.*\}|\[.*\])", clean, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError:
                    pass
            return None

    

    def __call__(self, state: AgentState) -> dict:
        return self.run(state)
    
    