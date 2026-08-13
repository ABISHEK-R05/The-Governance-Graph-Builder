from fastapi import APIRouter, HTTPException, Body, WebSocket, WebSocketDisconnect
from typing import Dict, Any
from api.models import (
    GraphResponse, StatsResponse, QueryResultResponse,
    BlastRadiusResponse, AgentConfigUpload, LogStreamPayload
)
from fastapi import UploadFile, File
import json
import tempfile
import os

class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass

manager = ConnectionManager()

def create_router(graph, ingestion_service, query_engine):
    router = APIRouter()

    @router.get("/api/graph", response_model=GraphResponse)
    async def get_graph():
        """Return full graph as vis.js JSON"""
        return graph.to_visjs_json()

    @router.get("/api/graph/stats", response_model=StatsResponse)
    async def get_stats():
        """Return node/edge stats"""
        return graph.get_stats()

    @router.get("/api/query/agent-tools/{agent_id}", response_model=QueryResultResponse)
    async def get_agent_tools(agent_id: str):
        """Query tools for an agent"""
        tools = query_engine.get_agent_tools(agent_id)
        return QueryResultResponse(query=f"agent-tools:{agent_id}", count=len(tools), results=tools)

    @router.get("/api/query/model-agents/{model_id}", response_model=QueryResultResponse)
    async def get_model_agents(model_id: str):
        """Query agents using a model"""
        agents = query_engine.get_model_agents(model_id)
        return QueryResultResponse(query=f"model-agents:{model_id}", count=len(agents), results=agents)

    @router.get("/api/query/datasource-agents/{datasource_id}", response_model=QueryResultResponse)
    async def get_datasource_agents(datasource_id: str):
        """Query agents accessing a datasource"""
        agents = query_engine.get_datasource_agents(datasource_id)
        return QueryResultResponse(query=f"datasource-agents:{datasource_id}", count=len(agents), results=agents)

    @router.get("/api/query/orphan-agents", response_model=QueryResultResponse)
    async def get_orphan_agents():
        """Query agents with no policy"""
        agents = query_engine.get_orphan_agents()
        return QueryResultResponse(query="orphan-agents", count=len(agents), results=agents)

    @router.get("/api/query/blast-radius/{tool_id}", response_model=BlastRadiusResponse)
    async def get_blast_radius(tool_id: str):
        """Get blast radius for a compromised tool"""
        result = query_engine.get_blast_radius(tool_id)
        tool_node = graph.get_node(tool_id) or {}
        
        return BlastRadiusResponse(
            tool_id=tool_id,
            tool_name=tool_node.get("label", tool_id),
            affected_agents=result["affected_agents"],
            affected_users=result["affected_users"],
            affected_datasources=result["affected_datasources"],
            total_affected=len(result["affected_nodes"]),
            risk_paths=result["risk_paths"],
            subgraph=result["subgraph"]
        )

    @router.post("/api/ingest/reload", response_model=StatsResponse)
    async def reload_data():
        """Re-ingest all data from data dir"""
        graph.clear()
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        data_dir = os.path.join(base_dir, "data")
        
        ingestion_service.ingest_all(
            configs_dir=os.path.join(data_dir, "agent_configs"),
            logs_dir=os.path.join(data_dir, "runtime_logs"),
            policies_dir=os.path.join(data_dir, "policies")
        )
        return graph.get_stats()

    @router.put("/api/ingest/agent-config", response_model=StatsResponse)
    async def put_agent_config(payload: AgentConfigUpload):
        """Accept AgentConfigUpload body, save to temp file, ingest, return updated stats"""
        graph.clear()
        fd, temp_path = tempfile.mkstemp(suffix=".json")
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(payload.config, f)
            ingestion_service.reingest_agent_config(temp_path)
        finally:
            os.remove(temp_path)
            
        return graph.get_stats()

    @router.websocket("/api/ws/graph")
    async def websocket_endpoint(websocket: WebSocket):
        await manager.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            manager.disconnect(websocket)

    @router.post("/api/ingest/logs/stream")
    async def stream_logs(payload: LogStreamPayload):
        """Ingest live logs and broadcast deltas"""
        deltas = ingestion_service.ingest_single_run_log(payload.model_dump())
        await manager.broadcast({
            "event": "graph_updated",
            "data": deltas
        })
        return {"status": "success", "deltas": deltas}

    @router.post("/api/simulate")
    async def simulate_live_activity():
        """Trigger the simulation script logic directly from the backend"""
        import asyncio
        import uuid
        import datetime
        
        async def run_sim():
            def create_log(agent_id, tool_id):
                return {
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
            
            # Send 3 logs with delays
            for agent, tool in [("agent_complex", "tool_sql_executor"), 
                              ("agent_complex", "tool_chart_generator"), 
                              ("agent_simple", "tool_websearch")]:
                deltas = ingestion_service.ingest_single_run_log(create_log(agent, tool))
                await manager.broadcast({"event": "graph_updated", "data": deltas})
                await asyncio.sleep(2)
                
        asyncio.create_task(run_sim())
        return {"status": "Simulation started in background"}

    @router.post("/api/ingest/log-file", response_model=StatsResponse)
    async def upload_log_file(file: UploadFile = File(...)):
        """Upload a runtime log file and ingest it"""
        graph.clear() # Clear existing mock data before ingesting log
        fd, temp_path = tempfile.mkstemp(suffix=".json")
        try:
            content = await file.read()
            with os.fdopen(fd, 'wb') as f:
                f.write(content)
            ingestion_service.ingest_runtime_logs(temp_path)
        finally:
            os.remove(temp_path)
            
        return graph.get_stats()

    @router.get("/api/sample-data")
    async def get_sample_data():
        """Return a sample agent config JSON for download"""
        return {
          "agent": {
            "id": "agent_fraud_detector",
            "name": "Fraud Detection Agent",
            "version": "1.5.0",
            "description": "Real-time fraud detection agent monitoring financial transactions and flagging suspicious activity",
            "status": "active"
          },
          "owner": {
            "id": "user_frank",
            "name": "Frank Johnson",
            "role": "Head of Risk",
            "department": "Finance"
          },
          "models": [
            {
              "id": "model_llama3",
              "name": "LLaMA 3 70B",
              "provider": "Meta",
              "version": "3.0",
              "parameters": "70B"
            }
          ],
          "tools": [
            {
              "id": "tool_transaction_monitor",
              "name": "Transaction Monitor",
              "type": "monitoring",
              "permissions": "read",
              "risk_level": "high"
            },
            {
              "id": "tool_alert_dispatcher",
              "name": "Alert Dispatcher",
              "type": "notification",
              "permissions": "write",
              "risk_level": "medium"
            }
          ],
          "data_sources": [
            {
              "id": "ds_payment_ledger",
              "name": "Payment Ledger",
              "type": "postgresql",
              "sensitivity": "highly_confidential",
              "owner": "finance_ops"
            },
            {
              "id": "ds_fraud_rules_db",
              "name": "Fraud Rules Database",
              "type": "redis",
              "sensitivity": "confidential",
              "owner": "risk_team"
            }
          ],
          "tool_data_access": [
            {
              "tool_id": "tool_transaction_monitor",
              "datasource_id": "ds_payment_ledger"
            },
            {
              "tool_id": "tool_transaction_monitor",
              "datasource_id": "ds_fraud_rules_db"
            }
          ],
          "policies": []
        }

    return router
