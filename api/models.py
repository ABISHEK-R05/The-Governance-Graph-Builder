from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class NodeResponse(BaseModel):
    id: str
    type: str = Field(default="Unknown", alias="group")
    label: str
    attributes: Dict[str, Any] = Field(default_factory=dict)
    title: str = ""

class EdgeResponse(BaseModel):
    from_node: str = Field(alias='from')
    to_node: str = Field(alias='to')
    label: str
    attributes: Dict[str, Any] = Field(default_factory=dict)
    arrows: str = "to"
    title: str = ""

class GraphResponse(BaseModel):
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]

class StatsResponse(BaseModel):
    node_counts: Dict[str, int]
    edge_count: int
    total_nodes: int

class QueryResultResponse(BaseModel):
    query: str
    count: int
    results: List[Dict[str, Any]]

class BlastRadiusResponse(BaseModel):
    tool_id: str
    tool_name: str
    affected_agents: List[Dict[str, Any]]
    affected_users: List[Dict[str, Any]]
    affected_datasources: List[Dict[str, Any]]
    total_affected: int
    risk_paths: List[str]
    subgraph: GraphResponse

class AgentConfigUpload(BaseModel):
    config: Dict[str, Any]

class NLQueryRequest(BaseModel):
    query: str

class LogStreamPayload(BaseModel):
    run_id: str
    agent_id: str
    timestamp: str
    tool_invocations: List[Dict[str, Any]]

