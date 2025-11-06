import os
import sys
from pathlib import Path
from typing import List
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import requests

sys.path.append(str(Path(__file__).parent.parent))

from task_3.agent import LegalAgent
from task_3.tools import SearchTools
from task_4.models import (
    QueryRequest, QueryResponse, Source,
    GraphSearchRequest, VectorSearchRequest, SearchResult,
    HealthResponse, StatsResponse
)
from task_4.dependencies import get_db_connections, DatabaseConnections


agent = None
tools = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global agent, tools
    agent = LegalAgent()
    tools = SearchTools()
    print("Startup: Agent and tools initialized")
    yield
    agent.close()
    tools.close()
    print("Shutdown: Connections closed")


app = FastAPI(
    title="Czech Legal AI API",
    description="AI-powered API for querying Czech legislation",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "Czech Legal AI API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check(db: DatabaseConnections = Depends(get_db_connections)):
    neo4j_status = "ok"
    qdrant_status = "ok"
    ollama_status = "ok"
    
    try:
        db.neo4j_driver.verify_connectivity()
    except:
        neo4j_status = "error"
    
    try:
        db.qdrant.get_collections()
    except:
        qdrant_status = "error"
    
    try:
        ollama_url = os.getenv('OLLAMA_BASE_URL', 'http://localhost:11434')
        response = requests.get(f"{ollama_url}/api/tags", timeout=5)
        if response.status_code != 200:
            ollama_status = "error"
    except:
        ollama_status = "error"
    
    overall_status = "healthy" if all(s == "ok" for s in [neo4j_status, qdrant_status, ollama_status]) else "degraded"
    
    return {
        "status": overall_status,
        "neo4j": neo4j_status,
        "qdrant": qdrant_status,
        "ollama": ollama_status
    }


@app.get("/stats", response_model=StatsResponse, tags=["System"])
async def get_stats(db: DatabaseConnections = Depends(get_db_connections)):
    try:
        with db.neo4j_driver.session() as session:
            stats = session.run("""
                MATCH (l:Law)
                OPTIONAL MATCH (l)-[:HAS_SECTION]->(s:Section)
                RETURN count(DISTINCT l) as laws, count(DISTINCT s) as sections
            """).single()
        
        collection_info = db.qdrant.get_collection("legal_texts")
        embeddings = collection_info.points_count
        
        return {
            "total_laws": stats['laws'],
            "total_sections": stats['sections'],
            "total_embeddings": embeddings
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query", response_model=QueryResponse, tags=["Agent"])
async def query_agent(request: QueryRequest):
    if not agent:
        raise HTTPException(status_code=503, detail="Agent not initialized")
    
    try:
        result = agent.query(request.question)
        
        sources = []
        for src in result.get('sources', [])[:request.max_sources]:
            sources.append(Source(
                law_id=src.get('law_id', 'Unknown'),
                section_number=src.get('section_number', 'Unknown'),
                section_text=src.get('section_text', ''),
                score=src.get('score'),
                source_type=src.get('source', 'unknown')
            ))
        
        return QueryResponse(
            answer=result['answer'],
            sources=sources,
            reasoning_trace=result['reasoning_trace'],
            status='success'
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/search/graph", response_model=List[SearchResult], tags=["Search"])
async def graph_search(request: GraphSearchRequest):
    if not tools:
        raise HTTPException(status_code=503, detail="Search tools not initialized")
    
    try:
        results = tools.graph_search(
            law_id=request.law_id,
            section_number=request.section_number,
            keyword=request.keyword,
            limit=request.limit
        )
        
        return [
            SearchResult(
                law_id=r.get('law_id', 'Unknown'),
                law_title=r.get('law_title'),
                section_number=r.get('section_number', 'Unknown'),
                section_text=r.get('section_text', ''),
                source='graph'
            )
            for r in results
        ]
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/search/vector", response_model=List[SearchResult], tags=["Search"])
async def vector_search(request: VectorSearchRequest):
    if not tools:
        raise HTTPException(status_code=503, detail="Search tools not initialized")
    
    try:
        results = tools.vector_search(request.query, limit=request.limit)
        
        return [
            SearchResult(
                law_id=r.get('law_id', 'Unknown'),
                section_number=r.get('section_number', 'Unknown'),
                section_text=r.get('section_text', ''),
                score=r.get('score'),
                source='vector'
            )
            for r in results
        ]
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/search/hybrid", response_model=List[SearchResult], tags=["Search"])
async def hybrid_search(request: VectorSearchRequest):
    if not tools:
        raise HTTPException(status_code=503, detail="Search tools not initialized")
    
    try:
        results = tools.hybrid_search(request.query, limit=request.limit)
        
        return [
            SearchResult(
                law_id=r.get('law_id', 'Unknown'),
                law_title=r.get('law_title'),
                section_number=r.get('section_number', 'Unknown'),
                section_text=r.get('section_text', ''),
                score=r.get('score'),
                source=r.get('source', 'hybrid')
            )
            for r in results
        ]
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)