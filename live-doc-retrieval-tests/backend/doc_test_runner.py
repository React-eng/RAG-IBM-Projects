"""
Live Doc Tests: the test runner.

A "doc test" is a question a reader will ask plus the facts a correct answer
must contain, e.g.  "How long do I have to return something?" -> ["30 days"].
Each time the draft changes, we run every test through a tiny RAG retriever
(the same retrieval step a support chatbot would use on this page) and check
whether the passages it would hand to an LLM actually contain the facts.

Pipeline for one run
--------------------
1. CHUNK     split the draft into passages (heading-aware, ~60 words each),
             keeping character offsets so the UI can highlight them.
2. SCORE     score every (question, chunk) pair:
               * lexical: TF-IDF on stemmed words + TF-IDF on character
                 3-5-grams (catches "return" vs "returns" vs "returning")
               * dense (optional): cosine of MiniLM sentence embeddings
             With MiniLM installed the score is a hybrid of both.
3. RETRIEVE  take the top-k chunks above the relevance bar.
4. ASSERT    check the expected facts against the retrieved chunks and give
             each test one status (see Status below).
5. EXPLAIN   pick the single sentence a reader would see as "the answer" and
             write a one-line, plain-English reason for the status.

Nothing here calls an LLM: every status is computed from scores and string
checks, so it's fast enough to run on every keystroke and gives the same
answer every time.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

Status = Literal["pass", "conflict", "buried", "missing_fact", "no_answer"]
"""
pass          retrieval finds the right passage and it contains every expected fact
conflict      it passes, but another relevant passage states a different number
              for the same thing (e.g. "30 days" here, "45 days" in the FAQ)
buried        the fact IS in the draft, but not in the passages retrieval picks
              for this question, so a chatbot would miss it (a wording problem)
missing_fact  a relevant passage is found but the fact isn't in the draft at all
no_answer     nothing in the draft is relevant enough to the question
"""

# --------------------------------------------------------------------------
# 1. Chunking
# --------------------------------------------------------------------------

MAX_WORDS = 60  # small chunks keep highlights tight; one paragraph is usually one chunk


@dataclass
class Sentence:
    start: int  # character offsets into the draft
    end: int
    text: str


@dataclass
class Chunk:
    id: int
    start: int
    end: int
    heading: str
    sentences: list[Sentence] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(s.text for s in self.sentences)

    @property
    def index_text(self) -> str:
        # "Contextual chunk header": prefixing the section heading lets a question
        # about "repairs" match a paragraph under "## Repairs" that never says the word.
        return f"{self.heading}. {self.text}" if self.heading else self.text


_SENTENCE = re.compile(r"[^.!?\n]+(?:[.!?]+|$)", re.M)


def chunk_draft(draft: str) -> list[Chunk]:
    """Split the draft into heading-aware passages with character offsets."""
    chunks: list[Chunk] = []
    heading = ""
    # Paragraphs are separated by blank lines. We walk them with offsets intact.
    for para in re.finditer(r"[^\n](?:.|\n(?!\s*\n))*", draft):
        block, base = para.group(0), para.start()
        # Peel off heading lines ("## Returns") at the top of the block; the text
        # under them may start on the very next line.
        while block.lstrip().startswith("#"):
            line_end = block.find("\n")
            line = block if line_end == -1 else block[:line_end]
            heading = line.strip().lstrip("#").strip()
            if line_end == -1:
                block = ""
                break
            block, base = block[line_end + 1 :], base + line_end + 1
        current: Chunk | None = None
        words = 0
        for m in _SENTENCE.finditer(block):
            raw = m.group(0)
            # Trim spaces and leftover markdown emphasis ("**Q?** A." splits into
            # "**Q?" and "** A."), keeping offsets exact for highlighting.
            text = raw.strip(" \t*_")
            if not re.search(r"[A-Za-z0-9]", text):
                continue
            lead = len(raw) - len(raw.lstrip(" \t*_"))
            start = base + m.start() + lead
            sent = Sentence(start, start + len(text), text)
            n = len(text.split())
            # Start a new chunk at each paragraph, or when this one would get too long.
            if current is None or words + n > MAX_WORDS:
                current = Chunk(len(chunks), sent.start, sent.end, heading)
                chunks.append(current)
                words = 0
            current.sentences.append(sent)
            current.end = sent.end
            words += n
    return chunks


# --------------------------------------------------------------------------
# 2. Scoring
# --------------------------------------------------------------------------


def _stem(word: str) -> str:
    """A deliberately tiny stemmer: enough to match return/returns/returned."""
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9$%]+", text.lower())
    return [_stem(w) for w in words if w not in ENGLISH_STOP_WORDS]


def _cosine_rows(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a = a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9)
    b = b / np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-9)
    return a @ b.T


def lexical_scores(questions: list[str], passages: list[str]) -> np.ndarray:
    """(n_questions, n_passages) similarity from word + character TF-IDF.

    The vectorisers are fitted on this draft only, so IDF rewards words that are
    rare *in this document*: "zipper" counts for more than "item".
    """
    corpus = passages + questions
    word = TfidfVectorizer(tokenizer=_tokens, lowercase=False, token_pattern=None, sublinear_tf=True)
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    scores = []
    for vec in (word, char):
        try:
            X = vec.fit_transform(corpus).toarray()
        except ValueError:  # empty vocabulary (e.g. an empty draft)
            return np.zeros((len(questions), len(passages)))
        P, Q = X[: len(passages)], X[len(passages) :]
        scores.append(_cosine_rows(Q, P))
    # Character n-grams give every English pair a small baseline overlap, so we
    # weight the word score higher.
    return 0.6 * scores[0] + 0.4 * scores[1]


class DenseEmbedder:
    """Optional MiniLM sentence embeddings (via fastembed, ONNX, no PyTorch).

    Embeddings are cached by text hash: while you type, only the chunk you are
    editing changes, so every other chunk's vector is reused.
    """

    def __init__(self) -> None:
        self.model = None
        self._cache: dict[str, np.ndarray] = {}
        if os.environ.get("DOCTESTS_EMBEDDER", "").lower() == "lexical":
            print("[runner] lexical mode forced by DOCTESTS_EMBEDDER=lexical")
            return
        try:
            from fastembed import TextEmbedding

            model = TextEmbedding("sentence-transformers/all-MiniLM-L6-v2")
            list(model.embed(["warm-up"]))  # download now, not on the first keystroke
            self.model = model
        except Exception as exc:  # package missing, no network, ...
            print(f"[runner] MiniLM unavailable ({type(exc).__name__}); using lexical scoring only")

    def embed(self, texts: list[str]) -> np.ndarray:
        assert self.model is not None
        keys = [hashlib.sha1(t.encode()).hexdigest() for t in texts]
        todo = {k: t for t, k in zip(texts, keys) if k not in self._cache}
        if todo:
            for k, v in zip(todo, self.model.embed(list(todo.values()))):
                self._cache[k] = np.asarray(v, dtype="float32")
        result = np.stack([self._cache[k] for k in keys])
        if len(self._cache) > 5000:  # keep memory bounded during long editing sessions
            self._cache.clear()
        return result


# --------------------------------------------------------------------------
# 3-4. Facts, quantities and conflicts
# --------------------------------------------------------------------------


def _norm(text: str) -> str:
    """Normalise for fact matching: case, curly quotes, thousands commas, spacing."""
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    text = re.sub(r"\$\s+", "$", text)
    return re.sub(r"\s+", " ", text).strip()


def _find(fact: str, draft: str, lo: int = 0, hi: int | None = None) -> tuple[int, int] | None:
    """Find a fact in draft[lo:hi], ignoring case and whitespace. Returns offsets."""
    words = [re.escape(w) for w in _norm(fact).split()]
    if not words:
        return None
    pattern = re.compile(r"(?<![\w$])" + r"\s+".join(words) + r"(?!\w)", re.I)
    m = pattern.search(draft, lo, len(draft) if hi is None else hi)
    return (m.start(), m.end()) if m else None


_QTY = re.compile(r"(\$)?\s?(\d+(?:\.\d+)?)\s?(%|[A-Za-z]+)?")
_FILLER = {"business", "calendar", "working", "full", "more", "extra", "flat"}


@dataclass
class Quantity:
    value: float
    unit: str
    start: int
    end: int


def quantities(text: str, offset: int = 0) -> list[Quantity]:
    """Pull out numbers with their unit: "$6" -> (6, "$"), "30 days" -> (30, "day")."""
    out = []
    for m in _QTY.finditer(text):
        dollar, num, word = m.groups()
        if dollar:
            unit = "$"
        elif word:
            w = word.lower()
            if w in _FILLER:  # "5 business days" -> look one word further for the unit
                nxt = re.match(r"\s+([A-Za-z]+)", text[m.end():])
                w = nxt.group(1).lower() if nxt else w
            unit = _stem(w)
        else:
            continue  # a bare number has no unit to compare
        out.append(Quantity(float(num), unit, offset + m.start(), offset + m.end()))
    return out


# --------------------------------------------------------------------------
# The runner
# --------------------------------------------------------------------------


@dataclass
class DocTest:
    id: str
    question: str
    expect: list[str]


class Runner:
    def __init__(self) -> None:
        self.dense = DenseEmbedder()
        self.mode = "hybrid-minilm" if self.dense.model is not None else "lexical"
        # Default relevance bar per mode. Dense cosine scores run higher than TF-IDF
        # ones, so each mode needs its own bar. The UI has a slider to tune it.
        self.default_threshold = 0.30 if self.mode == "hybrid-minilm" else 0.12

    def score(self, questions: list[str], chunks: list[Chunk]) -> np.ndarray:
        passages = [c.index_text for c in chunks]
        lex = lexical_scores(questions, passages)
        if self.dense.model is None:
            return lex
        dense = _cosine_rows(self.dense.embed(questions), self.dense.embed(passages))
        return 0.7 * dense + 0.3 * lex  # hybrid: meaning from MiniLM, exact terms from TF-IDF

    def run(self, draft: str, tests: list[DocTest], threshold: float | None = None, top_k: int = 2) -> dict:
        bar = self.default_threshold if threshold is None else threshold
        chunks = chunk_draft(draft)
        out_chunks = [
            {"id": c.id, "start": c.start, "end": c.end, "heading": c.heading} for c in chunks
        ]
        active = [t for t in tests if t.question.strip()]
        if not chunks or not active:
            return {"chunks": out_chunks, "results": [self._empty(t) for t in tests], "threshold": bar}

        S = self.score([t.question for t in active], chunks)
        by_id = {t.id: self._check(t, S[i], chunks, draft, bar, top_k) for i, t in enumerate(active)}
        results = [by_id.get(t.id) or self._empty(t) for t in tests]
        return {"chunks": out_chunks, "results": results, "threshold": bar}

    # -- one test -----------------------------------------------------------

    def _check(self, t: DocTest, scores: np.ndarray, chunks: list[Chunk], draft: str, bar: float, top_k: int) -> dict:
        order = np.argsort(-scores)
        top = chunks[order[0]]
        top_score = float(scores[order[0]])
        # Retrieved = what a RAG chatbot would put in the LLM prompt for this question.
        retrieved = [chunks[i] for i in order[:top_k] if scores[i] >= bar]
        relevant = [chunks[i] for i in order if scores[i] >= bar]  # used for conflict checks

        facts = []
        for fact in [f for f in t.expect if f.strip()]:
            hit = next(((c, loc) for c in retrieved if (loc := _find(fact, draft, c.start, c.end))), None)
            anywhere = hit[1] if hit else _find(fact, draft)
            facts.append({
                "fact": fact,
                "in_retrieved": hit is not None,
                "in_draft": anywhere is not None,
                "where": {"start": anywhere[0], "end": anywhere[1]} if anywhere else None,
            })

        conflicts = self._conflicts(t, facts, relevant, draft, bar)

        # Decide the status. Order matters: the first rule that applies wins.
        missing = [f for f in facts if not f["in_retrieved"]]
        if not retrieved:
            status: Status = "buried" if any(f["in_draft"] for f in facts) else "no_answer"
        elif any(f["in_draft"] for f in missing):
            status = "buried"
        elif missing:
            status = "missing_fact"
        elif conflicts:
            status = "conflict"
        else:
            status = "pass"

        answer = self._answer_sentence(t, top if retrieved else None, draft)
        return {
            "id": t.id,
            "status": status,
            "score": round(top_score, 3),
            "evidence": [
                {"chunk_id": c.id, "start": c.start, "end": c.end, "score": round(float(scores[c.id]), 3)}
                for c in retrieved
            ],
            "best_guess": None if retrieved else {"chunk_id": top.id, "start": top.start, "end": top.end},
            "answer": answer,
            "facts": facts,
            "conflicts": conflicts,
            "explanation": self._explain(status, t, facts, conflicts, top_score, bar, top),
        }

    def _conflicts(self, t: DocTest, facts: list[dict], relevant: list[Chunk], draft: str, bar: float) -> list[dict]:
        """Another relevant passage gives a different number for the same unit.

        Example: expected "30 days"; the FAQ says "45 days" and is also relevant
        to "how long do I have to return?". A chatbot might quote either one.
        """
        expected = [q for f in facts if f["in_retrieved"] for q in quantities(f["fact"])]
        if not expected:
            return []
        # The passages that satisfied the test can't conflict with themselves:
        # "within 30 days ... within 5 business days" in one paragraph is two
        # different facts, not a contradiction.
        ok_spans = [(f["where"]["start"], f["where"]["end"]) for f in facts if f["where"]]
        others = [c for c in relevant if not any(c.start <= s0 < c.end for s0, _ in ok_spans)]
        found, seen = [], set()
        for c in others:
            for q in quantities(draft[c.start : c.end], c.start):
                if (q.start, q.end) in seen or not any(q.unit == e.unit and q.value != e.value for e in expected):
                    continue
                sent = next(s for s in c.sentences if s.start <= q.start <= s.end)
                # Only a sentence that is itself about the question counts.
                if lexical_scores([t.question], [sent.text, c.index_text])[0][0] < bar:
                    continue
                seen.add((q.start, q.end))
                found.append({
                    "chunk_id": c.id, "start": q.start, "end": q.end,
                    "value": draft[q.start : q.end].strip(), "sentence": sent.text,
                })
        return found

    def _answer_sentence(self, t: DocTest, chunk: Chunk | None, draft: str) -> dict | None:
        """The one sentence a reader would most likely be shown as the answer."""
        if chunk is None:
            return None
        sents = chunk.sentences
        sims = lexical_scores([t.question], [s.text for s in sents])[0] if len(sents) > 1 else np.ones(1)
        # A sentence that contains an expected fact beats one that only shares words.
        bonus = np.array([sum(1 for f in t.expect if f.strip() and _find(f, s.text)) for s in sents])
        best = sents[int(np.argmax(sims + bonus))]
        return {"text": best.text, "start": best.start, "end": best.end}

    @staticmethod
    def _explain(status: Status, t: DocTest, facts: list[dict], conflicts: list[dict], score: float, bar: float, top: Chunk) -> str:
        where = f'under "{top.heading}"' if top.heading else "in the draft"
        if status == "pass":
            if not facts:
                return f"A relevant passage {where} is found (score {score:.2f}). No expected fact set, so only relevance is checked."
            return f"The passage {where} is retrieved and states {', '.join(repr(f['fact']) for f in facts)}."
        if status == "conflict":
            c = conflicts[0]
            return f"Passes, but another relevant passage says {c['value']!r}. A chatbot could quote either one."
        if status == "buried":
            f = next(f for f in facts if f["in_draft"] and not f["in_retrieved"])
            return (f"{f['fact']!r} is in the draft, but not in the passage this question retrieves. "
                    "Readers (and chatbots) looking in the obvious place won't see it. Move it or reword that section.")
        if status == "missing_fact":
            f = next(f for f in facts if not f["in_draft"])
            return f"Retrieval finds the right section {where}, but the draft never says {f['fact']!r}."
        return f"Nothing in the draft is relevant enough (best score {score:.2f}, bar {bar:.2f}). The draft doesn't answer this yet."

    @staticmethod
    def _empty(t: DocTest) -> dict:
        return {"id": t.id, "status": "no_answer", "score": 0.0, "evidence": [], "best_guess": None,
                "answer": None, "facts": [], "conflicts": [],
                "explanation": "Write a question to run this test." if not t.question.strip() else "The draft is empty."}
