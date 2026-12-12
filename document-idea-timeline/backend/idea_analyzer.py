"""
Idea Timeline: the analysis engine.

Question this answers: "Across every saved version of this document, where was
<idea> stated, how firmly, and when did it change or disappear?"

Pipeline (one call to `Analyzer.analyze()`):

  1. CHUNK      every version into heading-aware passages, then sentences,
                keeping character offsets so the UI can highlight them.
  2. SCORE      each idea against every passage of every version
                (TF-IDF words + character n-grams, plus MiniLM embeddings if
                installed). Same retrieval step as a RAG chatbot, run once per
                version instead of once per question.
  3. LOCATE     the best passage per (idea, version). If it clears the
                relevance bar, the idea is "present" in that version, and we
                pick the single best sentence inside the passage.
  4. CLASSIFY   how strongly that sentence commits to the idea
                (must / should / maybe / out of scope), because similarity is
                not assertion: "Offline maps are out of scope" is *very*
                similar to "offline maps" but says the opposite.
  5. COMPARE    each version with the previous one and label the change:
                introduced, removed, returned, excluded, softened, firmed,
                moved (new section), reworded, edited, steady.

Everything is computed from the request: nothing is stored between calls
(except an in-memory embedding cache, since versions repeat most sentences).
"""

from __future__ import annotations

import difflib
import hashlib
import logging
import os
import re
from dataclasses import dataclass, field

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

log = logging.getLogger("idea-timeline")


# ---------------------------------------------------------------------------
# 1. Chunking
# ---------------------------------------------------------------------------

@dataclass
class Sentence:
    text: str
    start: int  # char offset in the version text
    end: int


@dataclass
class Chunk:
    """A retrievable passage: one paragraph or one bullet, plus its heading."""

    version: int
    heading: str
    text: str
    start: int
    end: int
    sentences: list[Sentence] = field(default_factory=list)

    @property
    def search_text(self) -> str:
        # "Contextual chunk header": prefixing the section heading means a
        # bullet like "- Must work with no signal" still matches an idea about
        # "offline maps" when it sits under "## Maps".
        return f"{self.heading}. {self.text}" if self.heading else self.text


HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*)$")
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")


def _sentences(text: str, base: int) -> list[Sentence]:
    """Split a passage into sentences, keeping absolute char offsets."""
    out: list[Sentence] = []
    pos = 0
    for part in SENT_SPLIT.split(text):
        idx = text.find(part, pos)
        if part.strip():
            out.append(Sentence(part.strip(), base + idx, base + idx + len(part)))
        pos = idx + len(part)
    return out


def chunk_version(text: str, version: int) -> list[Chunk]:
    """Paragraphs become passages; every bullet line is its own passage
    (spec docs are mostly bullets, and one bullet ~ one requirement)."""
    chunks: list[Chunk] = []
    heading = ""
    para_start: int | None = None
    para_lines: list[str] = []
    offset = 0

    def flush() -> None:
        nonlocal para_start, para_lines
        if para_start is not None and para_lines:
            body = "\n".join(para_lines)
            chunks.append(Chunk(version, heading, body, para_start, para_start + len(body),
                                _sentences(body, para_start)))
        para_start, para_lines = None, []

    for line in text.splitlines(keepends=True):
        stripped = line.rstrip("\n")
        h = HEADING.match(stripped)
        if h:
            flush()
            heading = h.group(1).strip()
        elif not stripped.strip():
            flush()
        elif BULLET.match(stripped):
            flush()
            # strip the "- " so the highlight and quotes start at the words
            lead = BULLET.match(stripped).end()  # type: ignore[union-attr]
            body = stripped[lead:]
            start = offset + lead
            chunks.append(Chunk(version, heading, body, start, start + len(body),
                                _sentences(body, start)))
        else:
            if para_start is None:
                para_start = offset
            para_lines.append(stripped)
        offset += len(line)
    flush()
    return chunks


# ---------------------------------------------------------------------------
# 2. Scoring: lexical TF-IDF, optionally blended with sentence embeddings
# ---------------------------------------------------------------------------

def _stem(word: str) -> str:
    """Tiny suffix stripper so 'maps'/'map', 'sharing'/'share' match.
    (A real stemmer like Porter is better; this keeps dependencies at zero.)"""
    for suf in ("ing", "ed", "es", "s", "ly"):
        if len(word) > len(suf) + 2 and word.endswith(suf):
            return word[: -len(suf)]
    return word


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [_stem(w) for w in words if w not in ENGLISH_STOP_WORDS]


class Embedder:
    """Optional MiniLM sentence embeddings via fastembed (ONNX, CPU, no key).

    Versions of one document repeat most of their sentences, so vectors are
    cached by text hash: analysing 20 versions costs about as much as 2.
    """

    def __init__(self) -> None:
        self.model = None
        self.cache: dict[str, np.ndarray] = {}
        if os.getenv("IDEATL_EMBEDDER", "auto") == "lexical":
            return
        try:
            from fastembed import TextEmbedding  # type: ignore

            self.model = TextEmbedding("sentence-transformers/all-MiniLM-L6-v2")
            log.info("MiniLM embeddings loaded")
        except Exception as exc:  # not installed or model download blocked
            log.info("Embeddings off (%s); using lexical scoring", exc.__class__.__name__)

    def encode(self, texts: list[str]) -> np.ndarray:
        assert self.model is not None
        keys = [hashlib.sha1(t.encode()).hexdigest() for t in texts]
        missing = [t for t, k in zip(texts, keys) if k not in self.cache]
        if missing:
            for t, v in zip(missing, self.model.embed(missing)):
                self.cache[hashlib.sha1(t.encode()).hexdigest()] = np.asarray(v, dtype=np.float32)
            if len(self.cache) > 50_000:  # crude bound on memory
                self.cache.clear()
        return np.vstack([self.cache[k] for k in keys])


class Scorer:
    """Fits on one analysis' passages, then scores ideas against any text.

    Lexical score = 0.6 x word TF-IDF cosine + 0.4 x character 3-5-gram cosine.
    Words give precision; character n-grams forgive spelling variants
    ("sign-in"/"signin", "offline"/"off-line"). With embeddings on, the final
    score is 0.7 x MiniLM cosine + 0.3 x lexical (hybrid search).
    """

    def __init__(self, corpus: list[str], embedder: Embedder) -> None:
        self.embedder = embedder
        self.words = TfidfVectorizer(tokenizer=_tokens, lowercase=False, token_pattern=None,
                                     sublinear_tf=True).fit(corpus)
        self.chars = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True).fit(corpus)

    def matrix(self, queries: list[str], texts: list[str]) -> np.ndarray:
        """(len(queries) x len(texts)) similarity matrix in 0..1."""
        if not texts:
            return np.zeros((len(queries), 0))
        lex = 0.6 * cosine_similarity(self.words.transform(queries), self.words.transform(texts)) \
            + 0.4 * cosine_similarity(self.chars.transform(queries), self.chars.transform(texts))
        if self.embedder.model is None:
            return lex
        q, t = self.embedder.encode(queries), self.embedder.encode(texts)
        q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-9
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        return 0.7 * np.clip(q @ t.T, 0, 1) + 0.3 * lex


# ---------------------------------------------------------------------------
# 4. Commitment: how firmly does the sentence state the idea?
# ---------------------------------------------------------------------------

# Checked in this order; the first match wins. Patterns are deliberately
# simple and visible so you can extend them for your own team's phrasing.
COMMITMENT_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("excluded", re.compile(
        r"\bout of scope\b|\bnot (?:be )?(?:in|part of|included|supported|planned|for)\b|\bwon'?t\b|"
        r"\bwill not\b|\bdeferred\b|\bdropped\b|\bno longer\b|\bpostponed\b")),
    ("maybe", re.compile(
        r"\bnice[- ]to[- ]have\b|\bif time allows\b|\bmay\b|\bmight\b|\bcould\b|\boptional(?:ly)?\b|"
        r"\bstretch goal\b|\blater\b|\bexplore\b|\bconsider\b|\bmaybe\b")),
    ("should", re.compile(r"\bshould\b|\baim to\b|\bwhere possible\b|\bplan to\b|\bideally\b|\bprefer")),
    ("must", re.compile(r"\bmust\b|\bshall\b|\brequired?\b|\bwill\b|\balways\b|\bguarantee")),
]
LEVEL = {"excluded": 0, "maybe": 1, "should": 2, "stated": 2, "must": 3}
LABEL = {"excluded": "out of scope", "maybe": "maybe / nice to have", "should": "should",
         "stated": "stated", "must": "must"}


def commitment(sentence: str) -> str:
    s = sentence.lower()
    for name, pattern in COMMITMENT_RULES:
        if pattern.search(s):
            return name
    return "stated"  # plain description, e.g. "Users can delete their account."


# ---------------------------------------------------------------------------
# 5. Compare consecutive versions
# ---------------------------------------------------------------------------

def word_diff(old: str, new: str) -> list[dict]:
    """Word-level diff for the UI: [{op: eq|del|ins, text}]."""
    a, b = re.findall(r"\S+\s*", old), re.findall(r"\S+\s*", new)
    ops: list[dict] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            ops.append({"op": "eq", "text": "".join(a[i1:i2])})
        else:
            if i2 > i1:
                ops.append({"op": "del", "text": "".join(a[i1:i2])})
            if j2 > j1:
                ops.append({"op": "ins", "text": "".join(b[j1:j2])})
    return ops


def text_ratio(a: str, b: str) -> float:
    return difflib.SequenceMatcher(a=a.lower().split(), b=b.lower().split(), autojunk=False).ratio()


# Event priority: when several things change at once, the cell shows the
# most important one (all of them are still listed in `notes`).
EVENT_ORDER = ["introduced", "returned", "removed", "excluded", "softened", "firmed",
               "moved", "reworded", "edited", "steady", "absent"]


@dataclass
class Version:
    id: str
    label: str
    text: str
    date: str | None = None
    note: str | None = None


@dataclass
class Idea:
    id: str
    text: str


class Analyzer:
    def __init__(self) -> None:
        self.embedder = Embedder()

    @property
    def mode(self) -> str:
        return "hybrid" if self.embedder.model is not None else "lexical"

    @property
    def default_threshold(self) -> float:
        # MiniLM cosines run higher than TF-IDF cosines, so the bar differs.
        return 0.42 if self.mode == "hybrid" else 0.25

    def analyze(self, versions: list[Version], ideas: list[Idea], threshold: float | None) -> dict:
        bar = self.default_threshold if threshold is None else threshold

        # 1. chunk every version
        chunks_by_v = [chunk_version(v.text, i) for i, v in enumerate(versions)]
        all_chunks = [c for cs in chunks_by_v for c in cs]
        if not all_chunks or not ideas:
            return {"threshold": bar, "mode": self.mode, "ideas": []}

        # 2. score every idea against every passage of every version at once
        scorer = Scorer([c.search_text for c in all_chunks] + [i.text for i in ideas], self.embedder)
        sims = scorer.matrix([i.text for i in ideas], [c.search_text for c in all_chunks])

        results = []
        for qi, idea in enumerate(ideas):
            cells = []
            col = 0
            for vi, chunks in enumerate(chunks_by_v):
                row = sims[qi, col: col + len(chunks)]
                col += len(chunks)
                cells.append(self._cell(scorer, idea, vi, chunks, row, bar))
            self._label_events(cells, versions)
            results.append({"id": idea.id, "text": idea.text, "cells": cells,
                            "summary": self._summary(cells, versions)})
        return {"threshold": bar, "mode": self.mode, "ideas": results}

    # 3. locate the idea inside one version
    def _cell(self, scorer: Scorer, idea: Idea, vi: int, chunks: list[Chunk],
              row: np.ndarray, bar: float) -> dict:
        if len(chunks) == 0:
            return {"version": vi, "present": False, "score": 0.0}
        best = int(np.argmax(row))
        chunk, score = chunks[best], float(row[best])
        cell: dict = {"version": vi, "present": score >= bar, "score": round(score, 3),
                      "heading": chunk.heading,
                      "passage": {"start": chunk.start, "end": chunk.end}}
        # Pick the sentence inside the passage that carries the idea; a
        # paragraph can mention three requirements with different strengths.
        sents = chunk.sentences or [Sentence(chunk.text, chunk.start, chunk.end)]
        s_scores = scorer.matrix([idea.text], [s.text for s in sents])[0]
        s = sents[int(np.argmax(s_scores))]
        cell["sentence"] = {"text": s.text, "start": s.start, "end": s.end}
        cell["commitment"] = commitment(s.text)
        return cell

    # 5. label what changed between neighbouring versions
    def _label_events(self, cells: list[dict], versions: list[Version]) -> None:
        seen_before = False
        prev_present: dict | None = None  # last cell where the idea was present
        for i, cell in enumerate(cells):
            prev = cells[i - 1] if i else None
            notes: list[str] = []
            if not cell["present"]:
                if prev and prev["present"]:
                    event = "removed"
                    notes.append(f"No passage clears the bar any more (best {cell['score']:.2f}).")
                else:
                    event = "absent"
            elif not prev or not prev["present"]:
                event = "returned" if seen_before else "introduced"
                if cell["commitment"] == "excluded":
                    notes.append("First appears already marked out of scope.")
                if event == "returned" and prev_present:
                    cell["diff"] = word_diff(prev_present["sentence"]["text"], cell["sentence"]["text"])
                    cell["diff_from"] = prev_present["version"]
            else:
                old, new = prev["sentence"]["text"], cell["sentence"]["text"]
                ratio = text_ratio(old, new)
                lo, ln = LEVEL[prev["commitment"]], LEVEL[cell["commitment"]]
                candidates: list[str] = []
                if cell["commitment"] == "excluded" and prev["commitment"] != "excluded":
                    candidates.append("excluded")
                elif ln < lo:
                    candidates.append("softened")
                elif ln > lo:
                    candidates.append("firmed")
                if prev["commitment"] != cell["commitment"]:
                    notes.append(f"Commitment: {LABEL[prev['commitment']]} → {LABEL[cell['commitment']]}.")
                if cell.get("heading") != prev.get("heading") and ratio >= 0.6:
                    candidates.append("moved")
                    notes.append(f"Moved from “{prev.get('heading') or '(top)'}” to “{cell.get('heading') or '(top)'}”.")
                if ratio < 0.6:
                    candidates.append("reworded")
                    notes.append(f"Wording changed a lot ({round(ratio * 100)}% of words kept).")
                elif ratio < 1:
                    candidates.append("edited")
                candidates.append("steady")
                event = min(candidates, key=EVENT_ORDER.index)
                if ratio < 1:
                    cell["diff"] = word_diff(old, new)
                    cell["diff_from"] = prev["version"]
            cell["event"] = event
            cell["notes"] = notes
            if cell["present"]:
                seen_before = True
                prev_present = cell
                if cell["commitment"] == "excluded":
                    notes.append("Retrieval finds it, but the sentence says it's not happening. "
                                 "Similar text is not the same as a commitment.")
            elif prev_present is not None:
                # For removed/absent cells, remember the last wording so the
                # user can recover it.
                cell["last_seen"] = {"version": prev_present["version"],
                                     "text": prev_present["sentence"]["text"]}

    def _summary(self, cells: list[dict], versions: list[Version]) -> str:
        parts = []
        for c in cells:
            v = versions[c["version"]].label
            e = c["event"]
            if e == "introduced":
                parts.append(f"{v}: introduced ({LABEL[c['commitment']]})")
            elif e == "returned":
                parts.append(f"{v}: came back ({LABEL[c['commitment']]})")
            elif e in ("softened", "firmed", "excluded"):
                parts.append(f"{v}: {e} to {LABEL[c['commitment']]}" if e != "excluded"
                             else f"{v}: marked out of scope")
            elif e in ("removed", "moved", "reworded"):
                parts.append(f"{v}: {e}")
        if not parts:
            return "Never clearly stated in any version (try rewording the idea or lowering the bar)."
        last = cells[-1]
        if not last["present"]:
            parts.append("not in the latest version")
        elif last["commitment"] == "excluded":
            parts.append("latest version says it's out of scope")
        else:
            parts.append(f"latest: {LABEL[last['commitment']]}")
        return " · ".join(parts)
