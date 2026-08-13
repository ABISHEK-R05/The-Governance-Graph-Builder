import pytest
from pathlib import Path
from graph.engine import GovernanceGraph
from graph.ingestion import IngestionService
from graph.queries import QueryEngine
import json


@pytest.fixture
def data_dir():
    return Path(__file__).parent.parent / 'data'


@pytest.fixture
def full_graph(data_dir):
    """Create a fully ingested graph with all 3 configs + policies + logs."""
    graph = GovernanceGraph()
    service = IngestionService(graph)
    service.ingest_all(
        configs_dir=str(data_dir / 'agent_configs'),
        logs_dir=str(data_dir / 'runtime_logs'),
        policies_dir=str(data_dir / 'policies')
    )
    return graph


class TestGraphBuilding:
    """Test that graphs are correctly built from configs of increasing complexity."""

    def test_graph_built_from_simple_config(self, data_dir):
        graph = GovernanceGraph()
        service = IngestionService(graph)
        service.ingest_agent_config(str(data_dir / 'agent_configs' / 'agent_simple.json'))
        # Simple: 1 Agent + 1 User + 1 Model + 1 Tool + 1 DataSource = 5 nodes minimum
        assert graph.node_count >= 5
        # Verify agent node exists
        agent = graph.get_node("agent_simple")
        assert agent is not None
        assert agent["type"] == "Agent"
        assert agent["label"] == "SimpleChat Bot"

    def test_graph_built_from_medium_config(self, data_dir):
        graph = GovernanceGraph()
        service = IngestionService(graph)
        service.ingest_agent_config(str(data_dir / 'agent_configs' / 'agent_medium.json'))
        # Medium: 1 Agent + 1 User + 1 Model + 3 Tools + 2 DataSources = 8 nodes
        assert graph.node_count >= 8
        agent = graph.get_node("agent_medium")
        assert agent is not None
        assert agent["label"] == "Customer Support Agent"

    def test_graph_built_from_complex_config(self, data_dir):
        graph = GovernanceGraph()
        service = IngestionService(graph)
        service.ingest_agent_config(str(data_dir / 'agent_configs' / 'agent_complex.json'))
        # Complex: 1 Agent + 2 Users + 2 Models + 5 Tools + 4 DataSources = 14 nodes
        assert graph.node_count >= 14
        agent = graph.get_node("agent_complex")
        assert agent is not None
        # Verify both owners exist
        assert graph.get_node("user_carol") is not None
        assert graph.get_node("user_dave") is not None
        # Verify both models exist
        assert graph.get_node("model_gpt4") is not None
        assert graph.get_node("model_gemini") is not None


class TestQueries:
    """Test all query functions return correct results."""

    def test_agent_tools_query(self):
        graph = GovernanceGraph()
        graph.add_typed_node("a1", "Agent", name="TestAgent")
        graph.add_typed_node("t1", "Tool", name="TestTool")
        graph.add_typed_node("t2", "Tool", name="AnotherTool")
        graph.add_typed_edge("a1", "t1", "HAS_TOOL")
        graph.add_typed_edge("a1", "t2", "HAS_TOOL")

        q = QueryEngine(graph)
        tools = q.get_agent_tools("a1")
        assert len(tools) == 2
        tool_ids = {t["id"] for t in tools}
        assert "t1" in tool_ids
        assert "t2" in tool_ids

    def test_agent_tools_with_real_data(self, full_graph):
        q = QueryEngine(full_graph)
        # agent_simple has 1 tool: tool_websearch
        tools = q.get_agent_tools("agent_simple")
        assert len(tools) == 1
        assert tools[0]["id"] == "tool_websearch"
        # agent_complex has 5 tools
        tools = q.get_agent_tools("agent_complex")
        assert len(tools) == 5

    def test_model_agents_query(self):
        graph = GovernanceGraph()
        graph.add_typed_node("a1", "Agent", name="Agent1")
        graph.add_typed_node("a2", "Agent", name="Agent2")
        graph.add_typed_node("m1", "Model", name="SharedModel")
        graph.add_typed_edge("a1", "m1", "USES_MODEL")
        graph.add_typed_edge("a2", "m1", "USES_MODEL")

        q = QueryEngine(graph)
        agents = q.get_model_agents("m1")
        assert len(agents) == 2

    def test_model_agents_with_real_data(self, full_graph):
        q = QueryEngine(full_graph)
        # model_gpt4 is shared between agent_simple and agent_complex
        agents = q.get_model_agents("model_gpt4")
        assert len(agents) == 2
        agent_ids = {a["id"] for a in agents}
        assert "agent_simple" in agent_ids
        assert "agent_complex" in agent_ids

    def test_datasource_agents_query(self):
        graph = GovernanceGraph()
        graph.add_typed_node("a1", "Agent", name="Agent1")
        graph.add_typed_node("d1", "DataSource", name="TestDS")
        graph.add_typed_edge("a1", "d1", "ACCESSES")

        q = QueryEngine(graph)
        agents = q.get_datasource_agents("d1")
        assert len(agents) == 1
        assert agents[0]["id"] == "a1"

    def test_datasource_agents_with_real_data(self, full_graph):
        q = QueryEngine(full_graph)
        # ds_customer_db is shared between agent_medium and agent_complex
        agents = q.get_datasource_agents("ds_customer_db")
        assert len(agents) == 2
        agent_ids = {a["id"] for a in agents}
        assert "agent_medium" in agent_ids
        assert "agent_complex" in agent_ids


class TestOrphanAgents:
    """Test orphan agent detection - agents with no policy attached."""

    def test_orphan_agents_query(self, full_graph):
        q = QueryEngine(full_graph)
        orphans = q.get_orphan_agents()
        # agent_complex has no policy bindings
        orphan_ids = {a["id"] for a in orphans}
        assert "agent_complex" in orphan_ids
        # agent_simple and agent_medium have policies
        assert "agent_simple" not in orphan_ids
        assert "agent_medium" not in orphan_ids

    def test_no_orphans_when_all_have_policies(self):
        graph = GovernanceGraph()
        graph.add_typed_node("a1", "Agent", name="Agent1")
        graph.add_typed_node("p1", "Policy", name="Policy1")
        graph.add_typed_edge("a1", "p1", "GOVERNED_BY")

        q = QueryEngine(graph)
        orphans = q.get_orphan_agents()
        assert len(orphans) == 0


class TestGraphUpdate:
    """Test that graph updates correctly when agent config changes."""

    def test_graph_update_on_config_change(self, tmp_path):
        graph = GovernanceGraph()
        service = IngestionService(graph)

        config = {
            "agent": {"id": "agent_test", "name": "TestBot", "version": "1.0"},
            "owner": {"id": "user_test", "name": "Tester", "role": "dev", "department": "eng"},
            "models": [{"id": "model_test", "name": "TestModel", "provider": "Test", "version": "1.0"}],
            "tools": [{"id": "tool_test1", "name": "Tool1", "type": "test", "permissions": "read", "risk_level": "low"}],
            "data_sources": [],
            "tool_data_access": [],
            "policies": []
        }

        config_file = tmp_path / "test_config.json"
        with open(config_file, "w") as f:
            json.dump(config, f)

        service.ingest_agent_config(str(config_file))
        initial_count = graph.node_count
        assert initial_count >= 4  # agent + user + model + tool

        # Add a new tool and re-ingest
        config["tools"].append({"id": "tool_test2", "name": "Tool2", "type": "test", "permissions": "write", "risk_level": "medium"})
        with open(config_file, "w") as f:
            json.dump(config, f)

        service.reingest_agent_config(str(config_file))
        assert graph.node_count == initial_count + 1
        assert graph.get_node("tool_test2") is not None


class TestBlastRadius:
    """Test blast radius analysis for compromised tools."""

    def test_blast_radius_basic(self):
        graph = GovernanceGraph()
        graph.add_typed_node("t1", "Tool", name="CompromisedTool")
        graph.add_typed_node("a1", "Agent", name="AffectedAgent")
        graph.add_typed_node("u1", "User", name="AffectedUser")
        graph.add_typed_node("d1", "DataSource", name="AffectedDS")

        graph.add_typed_edge("a1", "t1", "HAS_TOOL")
        graph.add_typed_edge("u1", "a1", "OWNS")
        graph.add_typed_edge("a1", "d1", "ACCESSES")
        graph.add_typed_edge("t1", "d1", "TOOL_ACCESSES")

        q = QueryEngine(graph)
        result = q.get_blast_radius("t1")
        assert len(result["affected_agents"]) == 1
        assert len(result["affected_users"]) == 1
        assert len(result["affected_datasources"]) >= 1
        assert len(result["risk_paths"]) >= 3
        assert "subgraph" in result

    def test_blast_radius_with_real_data(self, full_graph):
        q = QueryEngine(full_graph)
        # tool_sql_executor is high-risk, used by agent_complex
        result = q.get_blast_radius("tool_sql_executor")
        assert len(result["affected_agents"]) >= 1
        agent_ids = {a["id"] for a in result["affected_agents"]}
        assert "agent_complex" in agent_ids
        # Should affect users who own agent_complex
        assert len(result["affected_users"]) >= 1
        # Should affect datasources
        assert len(result["affected_datasources"]) >= 1

    def test_blast_radius_nonexistent_tool(self, full_graph):
        q = QueryEngine(full_graph)
        result = q.get_blast_radius("nonexistent_tool")
        assert len(result["affected_agents"]) == 0
        assert len(result["affected_users"]) == 0


class TestIntegration:
    """Full integration tests with all data sources."""

    def test_all_configs_ingested(self, full_graph):
        # All 3 agents should be present
        agents = full_graph.get_nodes_by_type("Agent")
        agent_ids = {a["id"] for a in agents}
        assert "agent_simple" in agent_ids
        assert "agent_medium" in agent_ids
        assert "agent_complex" in agent_ids

    def test_shared_nodes_deduplicated(self, full_graph):
        # model_gpt4 appears in both simple and complex configs
        # Should only be one node
        models = full_graph.get_nodes_by_type("Model")
        model_ids = [m["id"] for m in models]
        assert model_ids.count("model_gpt4") == 1

    def test_all_node_types_present(self, full_graph):
        stats = full_graph.get_stats()
        assert stats["node_counts"].get("User", 0) >= 3  # Alice, Bob, Carol, Dave
        assert stats["node_counts"].get("Agent", 0) == 3
        assert stats["node_counts"].get("Model", 0) >= 3
        assert stats["node_counts"].get("Tool", 0) >= 7
        assert stats["node_counts"].get("DataSource", 0) >= 4
        assert stats["node_counts"].get("Policy", 0) >= 2

    def test_visjs_export(self, full_graph):
        export = full_graph.to_visjs_json()
        assert "nodes" in export
        assert "edges" in export
        assert len(export["nodes"]) > 0
        assert len(export["edges"]) > 0
        # Each node should have required vis.js fields
        for node in export["nodes"]:
            assert "id" in node
            assert "label" in node
            assert "group" in node
