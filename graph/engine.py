import networkx as nx
import json
from typing import Dict, List, Any, Optional, Set, Tuple
from pathlib import Path

class GovernanceGraph:
    def __init__(self):
        self.graph = nx.DiGraph()

    def add_typed_node(self, node_id: str, node_type: str, **attributes):
        valid_types = {"User", "Agent", "Model", "Tool", "DataSource", "Policy"}
        if node_type not in valid_types:
            raise ValueError(f"Invalid node_type: {node_type}. Must be one of {valid_types}")
        
        attrs = {"label": attributes.get("name", node_id)}
        attrs.update(attributes)
        attrs["type"] = node_type  # Ensure graph node_type is never overwritten by config fields
        
        if self.graph.has_node(node_id):
            nx.set_node_attributes(self.graph, {node_id: attrs})
        else:
            self.graph.add_node(node_id, **attrs)

    def add_typed_edge(self, source: str, target: str, relationship: str, **attributes):
        if not self.graph.has_node(source):
            raise ValueError(f"Source node {source} does not exist.")
        if not self.graph.has_node(target):
            raise ValueError(f"Target node {target} does not exist.")
            
        attrs = {"relationship": relationship, "label": relationship}
        attrs.update(attributes)
        self.graph.add_edge(source, target, **attrs)

    def remove_node_cascade(self, node_id: str):
        if self.graph.has_node(node_id):
            self.graph.remove_node(node_id)

    def get_nodes_by_type(self, node_type: str) -> List[dict]:
        return [{"id": n, **d} for n, d in self.graph.nodes(data=True) if d.get("type") == node_type]

    def get_node(self, node_id: str) -> Optional[dict]:
        if self.graph.has_node(node_id):
            return {"id": node_id, **self.graph.nodes[node_id]}
        return None

    def to_visjs_json(self) -> dict:
        nodes = []
        for n, d in self.graph.nodes(data=True):
            title = "<br>".join([f"<b>{k}</b>: {v}" for k, v in d.items()])
            nodes.append({
                "id": n,
                "label": d.get("label", n),
                "group": d.get("type", "Unknown"),
                "title": title
            })
            
        edges = []
        for u, v, d in self.graph.edges(data=True):
            title = "<br>".join([f"<b>{k}</b>: {v}" for k, v in d.items()])
            edges.append({
                "from": u,
                "to": v,
                "label": d.get("label", "RELATED"),
                "arrows": "to",
                "title": title
            })
            
        return {"nodes": nodes, "edges": edges}

    def get_stats(self) -> dict:
        counts = {}
        for _, d in self.graph.nodes(data=True):
            t = d.get("type", "Unknown")
            counts[t] = counts.get(t, 0) + 1
        return {"node_counts": counts, "edge_count": self.graph.number_of_edges(), "total_nodes": self.graph.number_of_nodes()}

    def clear(self):
        self.graph.clear()

    def save_to_file(self, filepath: str):
        data = nx.node_link_data(self.graph)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)

    def load_from_file(self, filepath: str):
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.graph = nx.node_link_graph(data)
        
    @property
    def node_count(self) -> int:
        return self.graph.number_of_nodes()
        
    @property
    def edge_count(self) -> int:
        return self.graph.number_of_edges()
