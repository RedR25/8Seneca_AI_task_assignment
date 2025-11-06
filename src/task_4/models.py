from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500, description="Legal question to ask")
    max_sources: int = Field(5, ge=1, le=20, description="Maximum number of sources to return")


class Source(BaseModel):
    law_id: str
    section_number: str
    section_text: str
    score: Optional[float] = None
    source_type: str


class QueryResponse(BaseModel):
    answer: str
    sources: List[Source]
    reasoning_trace: List[Dict[str, str]]
    status: str


class GraphSearchRequest(BaseModel):
    law_id: Optional[str] = None
    section_number: Optional[str] = None
    keyword: Optional[str] = None
    limit: int = Field(5, ge=1, le=20)


class VectorSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    limit: int = Field(5, ge=1, le=20)


class SearchResult(BaseModel):
    law_id: str
    law_title: Optional[str] = None
    section_number: str
    section_text: str
    score: Optional[float] = None
    source: str


class HealthResponse(BaseModel):
    status: str
    neo4j: str
    qdrant: str
    ollama: str


class StatsResponse(BaseModel):
    total_laws: int
    total_sections: int
    total_embeddings: int