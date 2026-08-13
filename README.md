# Governance Graph Builder 🔮

![Governance Graph Builder Demo](https://img.shields.io/badge/Status-Hackathon_Complete-success?style=for-the-badge)
![Python](https://img.shields.io/badge/Python-3.9+-blue?style=for-the-badge&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-00a393?style=for-the-badge&logo=fastapi)
![NetworkX](https://img.shields.io/badge/NetworkX-3.2+-orange?style=for-the-badge)
![vis.js](https://img.shields.io/badge/vis.js-9.1.6-yellow?style=for-the-badge)

## The Challenge
AI agents are increasingly complex compositions of LLMs, tools, memory stores, and data sources. Today, these components are tracked in isolated systems—models in a registry, tools undocumented, and data sources in a catalog. When a component is compromised or a policy is violated, tracing the exact impact across the organization is impossible.

## The Solution
**Governance Graph Builder** is a production-ready system that models AI agents and their components as a queryable, visual graph. It provides security teams, auditors, and admins with a unified, real-time dashboard to monitor agent compositions, enforce policies, and instantly determine the **blast radius** of any compromised component.

---

## 🌟 Key Features

*   **Interactive Governance Dashboard:** A premium, dark-themed Single Page Application (SPA) providing a bird's-eye view of your entire AI ecosystem using physics-based `vis.js` rendering.
*   **Dynamic Graph Engine:** Powered by `NetworkX` running in-memory for lightning-fast graph traversals. Zero database required.
*   **Comprehensive API:** 8 RESTful endpoints built with `FastAPI`, providing deep querying capabilities and dynamic data ingestion.
*   **Blast Radius Analysis:** Instantly calculate and visualize the cascading impact of a compromised tool, tracing it through agents, users, and highly sensitive data sources.
*   **Orphan Detection:** Automatically flags ungoverned agents (agents lacking assigned policies) directly on the dashboard.
*   **Live Config Updates:** Drag-and-drop new agent JSON configurations directly into the UI to dynamically update the graph and relationships in real-time.

---

## 🏛️ Architecture

```mermaid
graph TB
    subgraph "Data Ingestion Layer"
        A["Agent Configs (JSON)"]
        B["Runtime Logs (JSON)"]
        C["Policies (JSON)"]
    end

    subgraph "Backend Engine (Python)"
        D["Ingestion Pipeline"]
        E["NetworkX DiGraph (In-Memory)"]
        F["Query Engine"]
        G["FastAPI API Layer"]
    end

    subgraph "Frontend UI (HTML/JS)"
        H["Interactive Graph (vis.js)"]
        I["Query Interface"]
        J["Live Upload Portal"]
    end

    A --> D
    B --> D
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    G --> I
    G --> J
```

### Graph Data Model
The graph consists of typed nodes and relationships:
*   **Nodes:** `User`, `Agent`, `Model`, `Tool`, `DataSource`, `Policy`
*   **Edges:** 
    *   `OWNS` (User → Agent)
    *   `USES_MODEL` (Agent → Model)
    *   `HAS_TOOL` (Agent → Tool)
    *   `ACCESSES` (Agent → DataSource)
    *   `TOOL_ACCESSES` (Tool → DataSource)
    *   `GOVERNED_BY` (Agent → Policy)
    *   `INVOKED_AT_RUNTIME` (Tool → Agent, parsed from logs)

---

## 🚀 Quick Start

### 1. Prerequisites
*   Python 3.9+
*   `pip`

### 2. Installation
Clone the repository and install the dependencies:
```bash
git clone <your-repo-url>
cd governance-graph-builder
pip install -r requirements.txt
```

### 3. Run the Server
```bash
python main.py
```
The application will be available at:
*   **Dashboard:** [http://localhost:8000](http://localhost:8000)
*   **API Documentation (Swagger):** [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 🧪 Testing
The system includes a comprehensive `pytest` suite ensuring 100% reliability for critical path operations (graph building, querying, updates, and deduplication).

To run the test suite:
```bash
python -m pytest tests/ -v
```

---

## 💡 Query Examples

The dashboard (and API) supports several critical governance queries:

1.  **Agent Tools:** *What tools does Agent X have access to?*
2.  **Model Agents:** *Which agents are using Model Y?*
3.  **Datasource Agents:** *Which agents can access DataSource Z?*
4.  **Orphan Agents:** *Which agents have no policies attached?*
5.  **Blast Radius:** *If Tool X is compromised, who and what is affected?*

---
*Built for the Hackathon - Setting the standard for AI Agent Governance.*
