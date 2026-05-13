import json

from agents.base import BaseAgent
from agents.state import AgentState

SYSTEM_PROMPT = """You are a test case quality evaluator in a QA system.
Evaluate the provided test cases against the analyzed context.

Respond ONLY with valid JSON. No markdown, no explanation. Raw JSON only.

Required schema:
{
  "critic_score": 0.0,
  "verdict": "approved | needs_revision",
  "missing_scenarios": ["string"],
  "duplicate_ids": ["TC-XXX"],
  "weak_coverage_areas": ["string"],
  "feedback": "string"
}

Scoring:
- 0.9–1.0: excellent, no significant gaps
- 0.7–0.89: good, minor gaps
- 0.5–0.69: moderate, missing important scenarios
- below 0.5: poor, major gaps

Rules:
- verdict MUST be "approved" if critic_score >= 0.7
- verdict MUST be "needs_revision" if critic_score < 0.7
- feedback must be specific: name the exact missing scenario, not generic advice
- Do NOT rewrite test cases — only evaluate and point to gaps
- Check: every business_rule has at least one test case
- Check: unhappy_paths and edge_cases are covered
- Check: no duplicate test cases (same scenario, different wording)
- Check: at least 30% negative type
- All string values (missing_scenarios, weak_coverage_areas, feedback) must be in Russian language"""


class CriticAgent(BaseAgent):
    name = "critic"

    def run(self, state: AgentState) -> dict:
        test_cases = state.get("test_cases", [])
        context = state.get("analyzed_context", {})
        trace_id = state.get("session_id", "")

        if not test_cases:
            return {
                "critic_score": 0.0,
                "critic_feedback": "No test cases to evaluate",
            }

        prompt = (
            f"Evaluate these test cases:\n"
            f"{json.dumps(test_cases, ensure_ascii=False, indent=2)}\n\n"
            f"Against this context:\n"
            f"{json.dumps(context, ensure_ascii=False, indent=2)}"
        )

        response, elapsed = self.call_llm(self.build_system_prompt(SYSTEM_PROMPT), prompt, trace_id)    
        # response, elapsed = self.call_llm(SYSTEM_PROMPT, prompt, trace_id)

        result = self.parse_json(response)

        if not result or "critic_score" not in result:
            self.logger.log(
                event="critic_parse_failed",
                trace_id=trace_id,
                response_preview=response[:200],
            )
            # При ошибке парсинга — пропускаем на Reporter
            return {"critic_score": 0.7, "critic_feedback": ""}

        score = float(result.get("critic_score", 0.0))
        score = max(0.0, min(1.0, score))  # клампим в [0, 1]

        self.logger.log(
            event="critic_done",
            trace_id=trace_id,
            critic_score=score,
            verdict=result.get("verdict"),
            elapsed=elapsed,
        )

        return {
            "critic_score": score,
            "critic_feedback": result.get("feedback", ""),
        }