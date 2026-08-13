from graph.engine import GovernanceGraph
import json
from pathlib import Path
from typing import Optional

class IngestionService:
    def __init__(self, graph: GovernanceGraph):
        self.graph = graph

    def ingest_agent_config(self, config_path: str):
        with open(config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        agent_data = data.get("agent", {})
        agent_id = agent_data.get("id")
        if not agent_id:
            return

        self.graph.add_typed_node(agent_id, "Agent", **agent_data)

        owner_data = data.get("owner", {})
        owner_id = owner_data.get("id")
        if owner_id:
            self.graph.add_typed_node(owner_id, "User", **owner_data)
            try:
                self.graph.add_typed_edge(owner_id, agent_id, "OWNS")
            except ValueError:
                pass

        # Handle additional owners (e.g., stakeholders with shared ownership)
        for extra_owner in data.get("additional_owners", []):
            extra_id = extra_owner.get("id")
            if extra_id:
                self.graph.add_typed_node(extra_id, "User", **extra_owner)
                try:
                    self.graph.add_typed_edge(extra_id, agent_id, "OWNS")
                except ValueError:
                    pass

        for model in data.get("models", []):
            model_id = model.get("id")
            if model_id:
                self.graph.add_typed_node(model_id, "Model", **model)
                try:
                    self.graph.add_typed_edge(agent_id, model_id, "USES_MODEL")
                except ValueError:
                    pass

        for tool in data.get("tools", []):
            tool_id = tool.get("id")
            if tool_id:
                self.graph.add_typed_node(tool_id, "Tool", **tool)
                try:
                    self.graph.add_typed_edge(agent_id, tool_id, "HAS_TOOL")
                except ValueError:
                    pass

        for ds in data.get("data_sources", []):
            ds_id = ds.get("id")
            if ds_id:
                self.graph.add_typed_node(ds_id, "DataSource", **ds)
                try:
                    self.graph.add_typed_edge(agent_id, ds_id, "ACCESSES")
                except ValueError:
                    pass

        for tda in data.get("tool_data_access", []):
            tool_id = tda.get("tool_id")
            ds_id = tda.get("datasource_id")
            if tool_id and ds_id:
                try:
                    self.graph.add_typed_edge(tool_id, ds_id, "TOOL_ACCESSES")
                except ValueError:
                    pass

        for policy_id in data.get("policies", []):
            if not self.graph.get_node(policy_id):
                self.graph.add_typed_node(policy_id, "Policy", id=policy_id, name=policy_id)
            try:
                self.graph.add_typed_edge(agent_id, policy_id, "GOVERNED_BY")
            except ValueError:
                pass

    def ingest_runtime_logs(self, logs_path: str):
        with open(logs_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Handle both single-run and multi-run formats
        runs = data.get("runs", [data] if "agent_id" in data else [])

        for run in runs:
            agent_id = run.get("agent_id")
            if not agent_id:
                continue

            for inv in run.get("tool_invocations", []):
                tool_id = inv.get("tool_id")
                if tool_id:
                    if not self.graph.get_node(tool_id):
                        self.graph.add_typed_node(tool_id, "Tool", id=tool_id)
                    if not self.graph.get_node(agent_id):
                        self.graph.add_typed_node(agent_id, "Agent", id=agent_id)
                    try:
                        self.graph.add_typed_edge(tool_id, agent_id, "INVOKED_AT_RUNTIME", timestamp=inv.get("timestamp"), status=inv.get("status"))
                    except ValueError:
                        pass

    def ingest_policies(self, policies_path: str):
        with open(policies_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for policy in data.get("policies", []):
            policy_id = policy.get("id")
            if policy_id:
                self.graph.add_typed_node(policy_id, "Policy", **policy)

        for binding in data.get("agent_policy_bindings", []):
            agent_id = binding.get("agent_id")
            policy_id = binding.get("policy_id")
            if agent_id and policy_id:
                if not self.graph.get_node(agent_id):
                    self.graph.add_typed_node(agent_id, "Agent", id=agent_id)
                if not self.graph.get_node(policy_id):
                    self.graph.add_typed_node(policy_id, "Policy", id=policy_id)
                try:
                    self.graph.add_typed_edge(agent_id, policy_id, "GOVERNED_BY")
                except ValueError:
                    pass

    def ingest_all(self, configs_dir: str, logs_dir: str, policies_dir: str):
        configs_path = Path(configs_dir)
        logs_path = Path(logs_dir)
        policies_path = Path(policies_dir)

        if configs_path.exists():
            for p in configs_path.glob("*.json"):
                self.ingest_agent_config(str(p))

        if policies_path.exists():
            for p in policies_path.glob("*.json"):
                self.ingest_policies(str(p))

        if logs_path.exists():
            for p in logs_path.glob("*.json"):
                self.ingest_runtime_logs(str(p))

    def reingest_agent_config(self, config_path: str):
        with open(config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        agent_id = data.get("agent", {}).get("id")
        if agent_id:
            self.graph.remove_node_cascade(agent_id)
            self.ingest_agent_config(config_path)
