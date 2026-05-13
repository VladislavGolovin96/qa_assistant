import json
import logging
from datetime import datetime, timezone


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
    )


class AgentLogger:
    def __init__(self, agent_name: str):
        self.agent_name = agent_name
        self.logger = logging.getLogger(agent_name)

    def log(self, event: str, trace_id: str, **kwargs):
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "agent": self.agent_name,
            "trace_id": trace_id,
            "event": event,
            **kwargs,
        }
        self.logger.info(json.dumps(record, ensure_ascii=False))

    def log_llm_call(self, trace_id: str, input_preview: str,
                     output_preview: str, duration: float, tokens: dict):
        self.log(
            event="llm_call",
            trace_id=trace_id,
            input_preview=input_preview[:100],
            output_preview=output_preview[:100],
            duration_seconds=duration,
            tokens=tokens,
        )