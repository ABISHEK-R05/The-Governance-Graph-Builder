from graph.engine import GovernanceGraph
from typing import List, Dict, Any, Set

class QueryEngine:
    def __init__(self, graph: GovernanceGraph):
        self.graph = graph

    def get_agent_tools(self, agent_id: str) -> List[dict]:
        tools = []
        if self.graph.graph.has_node(agent_id):
            for _, target, data in self.graph.graph.out_edges(agent_id, data=True):
                if data.get("relationship") == "HAS_TOOL":
                    node = self.graph.get_node(target)
                    if node:
                        tools.append(node)
        return tools

    def get_model_agents(self, model_id: str) -> List[dict]:
        agents = []
        if self.graph.graph.has_node(model_id):
            for source, _, data in self.graph.graph.in_edges(model_id, data=True):
                if data.get("relationship") == "USES_MODEL":
                    node = self.graph.get_node(source)
                    if node:
                        agents.append(node)
        return agents

    def get_datasource_agents(self, datasource_id: str) -> List[dict]:
        agents = []
        if self.graph.graph.has_node(datasource_id):
            for source, _, data in self.graph.graph.in_edges(datasource_id, data=True):
                if data.get("relationship") == "ACCESSES":
                    node = self.graph.get_node(source)
                    if node:
                        agents.append(node)
        return agents

    def get_orphan_agents(self) -> List[dict]:
        orphans = []
        for agent in self.graph.get_nodes_by_type("Agent"):
            has_policy = False
            agent_id = agent["id"]
            for _, target, data in self.graph.graph.out_edges(agent_id, data=True):
                if data.get("relationship") == "GOVERNED_BY":
                    has_policy = True
                    break
            if not has_policy:
                orphans.append(agent)
        return orphans

    def get_blast_radius(self, tool_id: str) -> dict:
        affected_agents = []
        affected_users = []
        affected_datasources = []
        affected_nodes = set()
        risk_paths = []
        
        affected_nodes.add(tool_id)

        if not self.graph.graph.has_node(tool_id):
            return {
                "affected_agents": [],
                "affected_users": [],
                "affected_datasources": [],
                "affected_nodes": [],
                "risk_paths": [],
                "subgraph": {"nodes": [], "edges": []}
            }
            
        # Agents using the tool
        for agent_id, _, data in self.graph.graph.in_edges(tool_id, data=True):
            if data.get("relationship") == "HAS_TOOL":
                agent = self.graph.get_node(agent_id)
                if agent:
                    if agent not in affected_agents:
                        affected_agents.append(agent)
                        affected_nodes.add(agent_id)
                        risk_paths.append(f"Tool {tool_id} compromises Agent {agent_id}")
                    
                    # Users owning affected agents
                    for user_id, _, u_data in self.graph.graph.in_edges(agent_id, data=True):
                        if u_data.get("relationship") == "OWNS":
                            user = self.graph.get_node(user_id)
                            if user and user not in affected_users:
                                affected_users.append(user)
                                affected_nodes.add(user_id)
                                risk_paths.append(f"Agent {agent_id} compromises User {user_id}")
                    
                    # Datasources affected agent accesses
                    for _, ds_id, ds_data in self.graph.graph.out_edges(agent_id, data=True):
                        if ds_data.get("relationship") == "ACCESSES":
                            ds = self.graph.get_node(ds_id)
                            if ds and ds not in affected_datasources:
                                affected_datasources.append(ds)
                                affected_nodes.add(ds_id)
                                risk_paths.append(f"Agent {agent_id} compromises DataSource {ds_id}")

        # Datasources tool accesses directly
        for _, ds_id, data in self.graph.graph.out_edges(tool_id, data=True):
            if data.get("relationship") == "TOOL_ACCESSES":
                ds = self.graph.get_node(ds_id)
                if ds and ds not in affected_datasources:
                    affected_datasources.append(ds)
                    affected_nodes.add(ds_id)
                    risk_paths.append(f"Tool {tool_id} compromises DataSource {ds_id}")

        subgraph_nx = self.graph.graph.subgraph(list(affected_nodes))
        
        # Build vis.js JSON for subgraph
        nodes = []
        for n, d in subgraph_nx.nodes(data=True):
            title = "<br>".join([f"<b>{k}</b>: {v}" for k, v in d.items()])
            nodes.append({
                "id": n,
                "label": d.get("label", n),
                "group": d.get("type", "Unknown"),
                "title": title
            })
            
        edges = []
        for u, v, d in subgraph_nx.edges(data=True):
            title = "<br>".join([f"<b>{k}</b>: {v}" for k, v in d.items()])
            edges.append({
                "from": u,
                "to": v,
                "label": d.get("label", "RELATED"),
                "arrows": "to",
                "title": title
            })

        return {
            "affected_agents": affected_agents,
            "affected_users": affected_users,
            "affected_datasources": affected_datasources,
            "affected_nodes": list(affected_nodes),
            "risk_paths": risk_paths,
            "subgraph": {"nodes": nodes, "edges": edges}
        }
