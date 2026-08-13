import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
import os
import contextlib

from graph.engine import GovernanceGraph
from graph.ingestion import IngestionService
from graph.queries import QueryEngine
from api.routes import create_router

graph = GovernanceGraph()
ingestion_service = IngestionService(graph)
query_engine = QueryEngine(graph)

@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    # Determine data directory path relative to main.py
    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, "data")
    
    # Run initial ingestion
    ingestion_service.ingest_all(
        configs_dir=os.path.join(data_dir, "agent_configs"),
        logs_dir=os.path.join(data_dir, "runtime_logs"),
        policies_dir=os.path.join(data_dir, "policies")
    )
    yield
    # Cleanup

app = FastAPI(
    title='Governance Graph Builder', 
    description='A system to build and query governance graphs for AI agents.', 
    version='1.0.0',
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

router = create_router(graph, ingestion_service, query_engine)
app.include_router(router)

# Mount frontend
frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/static", StaticFiles(directory=frontend_dir), name="static")

@app.get("/")
async def root():
    index_path = os.path.join(frontend_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Frontend not found"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
