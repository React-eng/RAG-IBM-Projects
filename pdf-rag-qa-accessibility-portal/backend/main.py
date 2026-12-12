"""
FastAPI backend for the PDF RAG portal (replaces the lab's Gradio UI).

Run:  uvicorn main:app --reload --port 8000
"""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))  # must run before ai_providers reads env vars

from fastapi import FastAPI, File, HTTPException, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from pdf_accessibility import A11yStore, diff_reports  # noqa: E402
from ai_providers import make_answerer, make_embedder, watsonx_enabled  # noqa: E402
from rag_pipeline import DocumentStore  # noqa: E402

MAX_UPLOAD_BYTES = 20 * 1024 * 1024

app = FastAPI(title="PDF RAG Portal")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

store = DocumentStore()
a11y_store = A11yStore()
answerer = make_answerer()


class AskRequest(BaseModel):
    doc_id: str
    question: str = Field(min_length=2, max_length=1000)


class Source(BaseModel):
    page: int
    snippet: str
    score: float


class AnswerResponse(BaseModel):
    answer: str
    sources: list[Source]


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "mode": "watsonx" if watsonx_enabled() else "local",
        "embedder": make_embedder().name,
        "answerer": answerer.name,
    }


async def _read_pdf(file: UploadFile) -> bytes:
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Please upload a .pdf file.")
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "PDF is larger than 20 MB.")
    return data


@app.post("/api/documents")
async def upload(file: UploadFile = File(...)) -> dict:
    data = await _read_pdf(file)
    try:
        doc = store.add(file.filename or "document.pdf", data)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {"doc_id": doc.id, "filename": doc.filename, "pages": doc.page_count, "chunks": len(doc.chunks)}


def _sources(hits) -> list[Source]:
    return [Source(page=c.page, snippet=c.text[:280], score=round(s, 3)) for c, s in hits]


@app.post("/api/ask", response_model=AnswerResponse)
def ask(req: AskRequest) -> AnswerResponse:
    doc = store.get(req.doc_id)
    if not doc:
        raise HTTPException(404, "Document not found. Upload it again (the server keeps PDFs in memory).")
    hits = store.retrieve(doc, req.question)
    answer = answerer.answer(req.question, [c.text for c, _ in hits])
    return AnswerResponse(answer=answer, sources=_sources(hits))


@app.post("/api/documents/{doc_id}/summary", response_model=AnswerResponse)
def summarize(doc_id: str) -> AnswerResponse:
    doc = store.get(doc_id)
    if not doc:
        raise HTTPException(404, "Document not found. Upload it again.")
    # Spread the summary across the document: take up to 8 evenly spaced chunks.
    step = max(1, len(doc.chunks) // 8)
    picked = doc.chunks[::step][:8]
    summary = answerer.summarize([c.text for c in picked])
    return AnswerResponse(answer=summary, sources=[Source(page=c.page, snippet=c.text[:280], score=0) for c in picked[:4]])


# ---------- Accessibility preview (tag tree -> semantic HTML, checks, version diff) ----------

@app.post("/api/a11y/documents")
async def a11y_upload(file: UploadFile = File(...)) -> dict:
    data = await _read_pdf(file)
    try:
        report = a11y_store.add(file.filename or "document.pdf", data)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:  # malformed PDFs can fail deep inside the parser
        raise HTTPException(422, f"Couldn't read this PDF's structure: {e}") from e
    return report.to_dict()


class DiffRequest(BaseModel):
    before_id: str
    after_id: str


@app.post("/api/a11y/diff")
def a11y_diff(req: DiffRequest) -> dict:
    before, after = a11y_store.get(req.before_id), a11y_store.get(req.after_id)
    if not before or not after:
        raise HTTPException(404, "Upload both versions again (the server keeps PDFs in memory).")
    return diff_reports(before, after)
