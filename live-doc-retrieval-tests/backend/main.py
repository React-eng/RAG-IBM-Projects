"""
FastAPI app for Live Doc Tests.

Routes
  GET  /api/info    which scoring mode is active + its default relevance bar
  GET  /api/sample  a sample draft and test questions for first load
  POST /api/run     run every doc test against the current draft

The frontend calls /api/run on (debounced) every keystroke. A run is pure
computation on the request body: no database, no session, nothing stored.

Run:  uvicorn main:app --port 8020 --reload
"""

from __future__ import annotations

import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from doc_test_runner import DocTest, Runner
from sample_article import SAMPLE_DRAFT, SAMPLE_TESTS

app = FastAPI(title="Live Doc Tests API")
# The Vite dev server proxies /api, so CORS is only needed if you call the API
# directly from another origin (e.g. a built frontend served elsewhere).
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5190"], allow_methods=["*"], allow_headers=["*"])

runner = Runner()  # loads MiniLM once at start-up if it's installed


class TestIn(BaseModel):
    id: str
    question: str = Field(max_length=500)
    expect: list[str] = Field(default_factory=list, max_length=10)


class RunIn(BaseModel):
    draft: str = Field(max_length=100_000)  # a help article, not a book
    tests: list[TestIn] = Field(max_length=50)
    threshold: float | None = Field(default=None, ge=0, le=1)
    top_k: int = Field(default=2, ge=1, le=5)


@app.get("/api/info")
def info() -> dict:
    return {"mode": runner.mode, "default_threshold": runner.default_threshold}


@app.get("/api/sample")
def sample() -> dict:
    return {"draft": SAMPLE_DRAFT, "tests": SAMPLE_TESTS}


@app.post("/api/run")
def run(body: RunIn) -> dict:
    t0 = time.perf_counter()
    tests = [DocTest(t.id, t.question, t.expect) for t in body.tests]
    out = runner.run(body.draft, tests, body.threshold, body.top_k)
    out["ms"] = round((time.perf_counter() - t0) * 1000, 1)
    out["mode"] = runner.mode
    return out
