import json

from agents.base import BaseAgent
from agents.state import AgentState
from tools.tools import search_similar_tests

SYSTEM_PROMPT = """You are a test case generator in a QA system.
Generate comprehensive test cases based on the provided context.
 
Respond ONLY with valid JSON. No markdown, no explanation. Raw JSON only.
 
Required schema:
{
  "test_cases": [
    {
      "id": "TC-001",
      "title": "string",
      "type": "positive | negative | edge",
      "priority": "P1 | P2 | P3",
      "preconditions": "string",
      "steps": ["string"],
      "expected_result": "string",
      "tags": ["string"]
    }
  ]
}
 
Priority assignment — be strict:
- P1: anything that blocks user access, causes data loss, security vulnerability,
  or breaks a core business rule. Examples: account lockout, null rejection,
  unauthorized access attempt — these are always P1.
- P2: incorrect behavior that does not block critical functions
- P3: cosmetic issues, minor UX inconsistencies
 
Business rules interpretation — read carefully:
- "blocks after 3 failed attempts" means: attempt 1 — no block, attempt 2 — no block,
  attempt 3 — block triggers. NEVER generate a test where a single failed attempt causes a block.
- Each business rule from the context must map to at least one dedicated test case.
- Do not combine multiple business rules into one test case.
 
General rules:
- Minimum 8 test cases, maximum 20
- At least 30% must be negative type
- Each test case must cover a unique scenario — no duplicates
- Steps must be specific and executable — avoid vague steps like "perform action"
- If critic_feedback is provided, address each point explicitly
- All string values (title, preconditions, steps, expected_result, tags) must be in Russian language"""

class TestGenAgent(BaseAgent):
    name = "testgen"

    def run(self, state: AgentState) -> dict:
        context = state.get("analyzed_context", {})
        iteration = state.get("iteration", 0)
        critic_feedback = state.get("critic_feedback", "")
        trace_id = state.get("session_id", "")

        similar = search_similar_tests.invoke({
            "query": state.get("input", ""),
            "n_results": 5,
        })

        self.logger.log(
            event="testgen_similar_search",
            trace_id=trace_id,
            found=similar.get("found", 0),
        )

        prompt = self._build_prompt(context, iteration, critic_feedback, similar)
        response, elapsed = self.call_llm(self.build_system_prompt(SYSTEM_PROMPT), prompt, trace_id)    
        #response, elapsed = self.call_llm(SYSTEM_PROMPT, prompt, trace_id)
        result = self.parse_json(response)

        if not result or "test_cases" not in result:
            self.logger.log(
                event="testgen_parse_failed",
                trace_id=trace_id,
                iteration=iteration,
                response_preview=response[:200],
            )
            return {"test_cases": []}

        test_cases = result["test_cases"]

        self.logger.log(
            event="testgen_done",
            trace_id=trace_id,
            iteration=iteration,
            test_cases_count=len(test_cases),
            elapsed=elapsed,
        )

        return {
            "test_cases": test_cases,
            "iteration": iteration + 1,
        }

    def _build_prompt(self, context: dict, iteration: int,
                      critic_feedback: str, similar: dict | None = None) -> str:
        parts = [
            "Generate test cases for the following context:\n",
            json.dumps(context, ensure_ascii=False, indent=2),
        ]

        if similar and similar.get("found", 0) > 0:
            parts.append(
                "\n\nThe following similar test cases already exist in the database. "
                "Do NOT duplicate them — generate only new, non-overlapping scenarios:\n"
                + json.dumps(similar["results"], ensure_ascii=False, indent=2)
            )

        if iteration > 0 and critic_feedback:
            parts.append(
                f"\n\nThis is iteration {iteration + 1}. "
                f"Previous test cases were reviewed. Address these issues:\n"
                f"{critic_feedback}"
            )

        return "\n".join(parts)