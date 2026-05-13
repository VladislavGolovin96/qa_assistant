from agents.base import BaseAgent
from agents.state import AgentState

SYSTEM_PROMPT = """You are a code and specification analyzer in a QA system.
Your only job is to extract testable information from the input and return it as JSON.

Respond ONLY with valid JSON. No markdown, no explanation. Raw JSON only.

Required schema:
{
  "source_type": "code | spec",
  "entities": ["string"],
  "business_rules": ["string"],
  "happy_paths": ["string"],
  "unhappy_paths": ["string"],
  "edge_cases": ["string"],
  "risk_areas": ["string"],
  "parse_warnings": ["string"]
}

For CODE: extract method names, parameters, conditions (if/else/switch),
thrown exceptions, external calls, and implied business rules.

For SPEC: extract actors, explicit business rules (numbers, limits, permissions),
implied rules, happy paths, error scenarios, and boundary conditions.

If a field has no data, return an empty array [].
Do not invent information not present in the input.
Add ambiguous or unclear items to parse_warnings.
All string values in the JSON must be written in Russian language."""


class AnalyzerAgent(BaseAgent):
    name = "analyzer"

    def run(self, state: AgentState) -> dict:
        input_text = state.get("input", "")
        source_type = state.get("source_type", "unknown")
        trace_id = state.get("session_id", "")

        prompt = (
            f"Analyze this {source_type} and extract testable information:\n\n"
            f"{input_text}"
        )

        response, elapsed = self.call_llm(self.build_system_prompt(SYSTEM_PROMPT), prompt, trace_id)    
        # response, elapsed = self.call_llm(SYSTEM_PROMPT, prompt, trace_id)

        context = self.parse_json(response)

        if not context or not isinstance(context, dict):
            self.logger.log(
                event="analyzer_parse_failed",
                trace_id=trace_id,
                response_preview=response[:200],
            )
            return {
                "analyzed_context": {
                    "source_type": source_type,
                    "entities": [],
                    "business_rules": [],
                    "happy_paths": [],
                    "unhappy_paths": [],
                    "edge_cases": [],
                    "risk_areas": [],
                    "parse_warnings": ["Failed to parse analyzer output"],
                }
            }

        # Гарантируем наличие всех ключей
        defaults = {
            "source_type": source_type,
            "entities": [],
            "business_rules": [],
            "happy_paths": [],
            "unhappy_paths": [],
            "edge_cases": [],
            "risk_areas": [],
            "parse_warnings": [],
        }
        context = {**defaults, **context}

        self.logger.log(
            event="analyzer_done",
            trace_id=trace_id,
            business_rules_count=len(context.get("business_rules", [])),
            elapsed=elapsed,
        )

        return {"analyzed_context": context}