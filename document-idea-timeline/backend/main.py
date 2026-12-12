"""
FastAPI app for Idea Timeline.

Routes
  GET  /api/info     scoring mode (lexical / hybrid) and its default relevance bar
  GET  /api/sample   eight versions of a sample spec + five ideas to track
  POST /api/git      read up to N committed versions of a file from a local git repo
  POST /api/analyze  versions + ideas  ->  ideas x versions grid of lifecycle events

The frontend re-runs /api/analyze (debounced) whenever an idea or the
relevance bar changes. Analysis is pure computation on the request body.

Run:  uvicorn main:app --port 8030 --reload
"""

from __future__ import annotations

import logging
import time

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from git_history import GitSourceError, file_versions
from sample_spec import SAMPLE_IDEAS, SAMPLE_VERSIONS
from idea_analyzer import Analyzer, Idea, Version

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Idea Timeline API")
# Only needed if the API is called directly from another origin; the Vite dev
# server proxies /api so the browser sees one origin.
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5200"], allow_methods=["*"], allow_headers=["*"])

analyzer = Analyzer()  # loads MiniLM once, if fastembed is installed


class VersionIn(BaseModel):
    id: str
    label: str = Field(max_length=60)
    text: str = Field(max_length=300_000)
    date: str | None = None
    note: str | None = Field(default=None, max_length=300)


class IdeaIn(BaseModel):
    id: str
    text: str = Field(min_length=1, max_length=300)


class AnalyzeIn(BaseModel):
    versions: list[VersionIn] = Field(min_length=1, max_length=40)
    ideas: list[IdeaIn] = Field(max_length=20)
    threshold: float | None = Field(default=None, ge=0, le=1)


class GitIn(BaseModel):
    repo: str = Field(max_length=1000)
    file: str = Field(max_length=1000)
    max_versions: int = Field(default=15, ge=2, le=40)


@app.get("/api/info")
def info() -> dict:
    return {"mode": analyzer.mode, "default_threshold": analyzer.default_threshold}


@app.get("/api/sample")
def sample() -> dict:
    return {"versions": SAMPLE_VERSIONS, "ideas": SAMPLE_IDEAS}


@app.post("/api/git")
def git(body: GitIn) -> dict:
    try:
        return {"versions": file_versions(body.repo, body.file, body.max_versions)}
    except GitSourceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/analyze")
def analyze(body: AnalyzeIn) -> dict:
    t0 = time.perf_counter()
    result = analyzer.analyze(
        [Version(v.id, v.label, v.text, v.date, v.note) for v in body.versions],
        [Idea(i.id, i.text) for i in body.ideas if i.text.strip()],
        body.threshold,
    )
    result["ms"] = round((time.perf_counter() - t0) * 1000)
    return result
