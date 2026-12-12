"""
The RAG pipeline from the Coursera lab, split into reusable steps:
load PDF -> split into chunks -> embed -> store -> retrieve -> answer.

Key difference from the lab: the lab rebuilt the whole vector DB on every
question. Here a PDF is indexed once on upload, and every question reuses it.
"""
from __future__ import annotations

import io
import uuid
from dataclasses import dataclass, field

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from pypdf.errors import DependencyError, PdfReadError

from ai_providers import Embedder, make_embedder


@dataclass
class Chunk:
    text: str
    page: int  # 1-based page number, so we can cite sources


@dataclass
class IndexedDocument:
    id: str
    filename: str
    page_count: int
    chunks: list[Chunk]
    vectors: np.ndarray
    embedder: Embedder = field(repr=False)


def load_pdf(data: bytes) -> list[tuple[int, str]]:
    """Step 1 (lab: PyPDFLoader). Returns (page_number, text) pairs."""
    try:
        reader = PdfReader(io.BytesIO(data))
        # Many forms are encrypted with an empty "user" password: they open fine
        # in a viewer but still need decrypting before we can read the text.
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("This PDF is password-protected. Remove the password and upload it again.")
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    except DependencyError as e:
        raise ValueError("This PDF is encrypted. Run `pip install cryptography` in the backend, then restart it.") from e
    except PdfReadError as e:
        raise ValueError(f"Couldn't read this PDF: {e}") from e


def split_pages(pages: list[tuple[int, str]]) -> list[Chunk]:
    """Step 2 (lab: RecursiveCharacterTextSplitter, same settings). Split per page to keep page numbers."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=50, length_function=len)
    return [
        Chunk(text=piece, page=page_no)
        for page_no, text in pages
        for piece in splitter.split_text(text)
        if piece.strip()
    ]


def _cosine(matrix: np.ndarray, query: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1) * (np.linalg.norm(query) or 1.0)
    norms[norms == 0] = 1.0
    return (matrix @ query) / norms


class DocumentStore:
    """Step 3 (lab: Chroma). A tiny in-memory vector store, one index per uploaded PDF."""

    def __init__(self) -> None:
        self._docs: dict[str, IndexedDocument] = {}

    def add(self, filename: str, data: bytes) -> IndexedDocument:
        pages = load_pdf(data)
        chunks = split_pages(pages)
        if not chunks:
            raise ValueError("No readable text found. Is this a scanned PDF without OCR?")
        embedder = make_embedder()
        vectors = embedder.embed_documents([c.text for c in chunks])
        doc = IndexedDocument(str(uuid.uuid4()), filename, len(pages), chunks, vectors, embedder)
        self._docs[doc.id] = doc
        return doc

    def get(self, doc_id: str) -> IndexedDocument | None:
        return self._docs.get(doc_id)

    def retrieve(self, doc: IndexedDocument, question: str, k: int = 4) -> list[tuple[Chunk, float]]:
        """Step 4 (lab: vectordb.as_retriever()). Top-k chunks by cosine similarity."""
        scores = _cosine(doc.vectors, doc.embedder.embed_query(question))
        top = np.argsort(scores)[::-1][:k]
        return [(doc.chunks[i], float(scores[i])) for i in top]
