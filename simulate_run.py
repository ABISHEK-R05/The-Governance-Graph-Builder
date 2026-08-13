import requests
import time
import uuid
import datetime

def send_live_log(agent_id, tool_id, delay=2):
    payload = {
        "run_id": f"run_{uuid.uuid4().hex[:8]}",
        "agent_id": agent_id,
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        "tool_invocations": [
            {
                "tool_id": tool_id,
                "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
                "status": "success",
                "duration_ms": 120
            }
        ]
    }
    print(f"Sending log: Agent {agent_id} -> Tool {tool_id}")
    res = requests.post("http://localhost:8000/api/ingest/logs/stream", json=payload)
    print("Response:", res.status_code, res.json())
    time.sleep(delay)

if __name__ == "__main__":
    print("Simulating real-time AI Agent activity...")
    send_live_log("agent_complex", "tool_sql_executor")
    send_live_log("agent_complex", "tool_chart_generator")
    send_live_log("agent_simple", "tool_websearch")
    print("Done!")
