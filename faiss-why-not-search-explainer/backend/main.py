"""
FastAPI backend for Why-Not Search.

Run:  uvicorn main:app --port 8010 --reload
Docs: http://localhost:8010/docs
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from search_engine import Engine

app = FastAPI(title="Why-Not Search")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5180", "http://127.0.0.1:5180"],
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = Engine()  # embeds the corpus and builds the FAISS index once, at startup


@app.get("/api/info")
def info() -> dict:
    return {"embedder": engine.embedder.mode, "index": engine.index.backend, "docs": len(engine.docs)}


@app.get("/api/docs")
def docs() -> list[dict]:
    return engine.docs


@app.get("/api/search")
def search(q: str = Query(min_length=1), k: int = Query(5, ge=1, le=20)) -> list[dict]:
    return engine.search(q, k)


class WhyNotRequest(BaseModel):
    query: str = Field(min_length=1)
    doc_id: int
    k: int = Field(5, ge=1, le=20)


@app.post("/api/why-not")
def why_not(req: WhyNotRequest) -> dict:
    if not 0 <= req.doc_id < len(engine.docs):
        raise HTTPException(404, "Unknown document")
    return engine.why_not(req.query, req.doc_id, req.k)
