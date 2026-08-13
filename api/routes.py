from fastapi import APIRouter, HTTPException, Body
from typing import Dict, Any
from api.models import (
    GraphResponse, StatsResponse, QueryResultResponse,
    BlastRadiusResponse, AgentConfigUpload
)
import json
import tempfile
import os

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
        fd, temp_path = tempfile.mkstemp(suffix=".json")
        try:
            with os.fdopen(fd, 'w') as f:
                json.dump(payload.config, f)
            ingestion_service.reingest_agent_config(temp_path)
        finally:
            os.remove(temp_path)
            
        return graph.get_stats()

    return router
