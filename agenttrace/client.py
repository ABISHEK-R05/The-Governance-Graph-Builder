import requests
import uuid
import datetime
from typing import Optional

class AgentTraceClient:
    """
    AgentTrace SDK for AI Agents.
    Easily integrate observability and governance into any AI Agent.
    """
    def __init__(self, agent_id: str, server_url: str = "http://localhost:8000"):
        self.agent_id = agent_id
        self.server_url = server_url.rstrip("/")
        self.run_id = f"run_{uuid.uuid4().hex[:8]}"

    def log_tool_invocation(self, tool_id: str, status: str = "success", duration_ms: int = 0) -> bool:
        """
        Call this immediately after your AI agent invokes a tool to stream the event to AgentTrace.
        Returns True if successful, False otherwise.
        """
        payload = {
            "run_id": self.run_id,
            "agent_id": self.agent_id,
            "timestamp": datetime.datetime.now(datetime.UTC).isoformat().replace("+00:00", "Z"),
            "tool_invocations": [
                {
                    "tool_id": tool_id,
                    "timestamp": datetime.datetime.now(datetime.UTC).isoformat().replace("+00:00", "Z"),
                    "status": status,
                    "duration_ms": duration_ms
                }
            ]
        }
        
        try:
            res = requests.post(
                f"{self.server_url}/api/ingest/logs/stream", 
                json=payload,
                timeout=2
            )
            res.raise_for_status()
            return True
        except Exception as e:
            # Silently fail so we don't crash the host agent's execution loop
            print(f"[AgentTrace] Failed to send live log: {e}")
            return False
