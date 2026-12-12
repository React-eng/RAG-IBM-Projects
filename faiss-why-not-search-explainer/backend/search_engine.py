"""
Search engine: embeddings + FAISS + the "why not?" explainer.

Lab concepts used (IBM "Semantic Similarity with FAISS"):
  * text preprocessing          -> _clean()
  * sentence embeddings         -> Embedder (MiniLM via fastembed, or an LSA fallback)
  * FAISS IndexFlatL2           -> VectorIndex
  * nearest-neighbour search    -> Engine.search()

New here: Engine.why_not() explains why a document you EXPECTED is not in the top-k.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

import numpy as np

from sample_posts import DOCS, Doc

# --------------------------------------------------------------------------
# 1. Preprocessing (same idea as the lab's preprocess_text: lowercase, strip
#    punctuation and extra whitespace)
# --------------------------------------------------------------------------

STOPWORDS = set(
    """a an the and or but if of to in on at by for with from up down out over under
    is are was were be been being am do does did done has have had having i me my we our
    you your he she it its they them their this that these those there here what which who
    how why when where can could would should will just so than then too very not no any
    some all each more most other such only own same into about after before again off once
    since every s t isn't wasn't don't doesn't it's i'm i've i'd can't""".split()
)


def _clean(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9.\-' ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _words(text: str) -> list[str]:
    """Query words as the user typed them (punctuation stripped)."""
    return [w for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9'.\-]*", text) if w.strip(".-'")]


# --------------------------------------------------------------------------
# 2. Embeddings
# --------------------------------------------------------------------------


class Embedder:
    """Turns texts into unit-length vectors.

    Preferred: all-MiniLM-L6-v2 through `fastembed` (ONNX, no PyTorch needed).
    It plays the same role as the Universal Sentence Encoder in the lab.
    Fallback: LSA (TF-IDF -> TruncatedSVD). It runs with no model download,
    but it only knows words seen in the corpus, so it is much less "semantic".
    """

    def __init__(self, corpus: list[str]) -> None:
        self.mode = "lsa"
        self._model = None
        try:
            if os.environ.get("WHYNOT_EMBEDDER") == "lsa":
                raise RuntimeError("LSA forced by WHYNOT_EMBEDDER=lsa")
            from fastembed import TextEmbedding  # optional dependency

            model = TextEmbedding("sentence-transformers/all-MiniLM-L6-v2")
            list(model.embed(["warm-up"]))  # forces the model download now, not on first search
            self._model = model
            self.mode = "minilm"
        except Exception as exc:  # no package, no network, etc.
            print(f"[engine] MiniLM unavailable ({type(exc).__name__}); using LSA fallback")
            from sklearn.decomposition import TruncatedSVD
            from sklearn.feature_extraction.text import TfidfVectorizer

            self._tfidf = TfidfVectorizer(stop_words="english", sublinear_tf=True)
            X = self._tfidf.fit_transform([_clean(t) for t in corpus])
            self._svd = TruncatedSVD(n_components=min(40, X.shape[1] - 1), random_state=0)
            self._svd.fit(X)

    def embed(self, texts: list[str]) -> np.ndarray:
        if self._model is not None:
            vecs = np.array(list(self._model.embed(texts)), dtype="float32")
        else:
            vecs = self._svd.transform(self._tfidf.transform([_clean(t) for t in texts])).astype("float32")
        # Normalise to length 1. Then squared L2 distance and cosine are linked:
        #   ||a - b||^2 = 2 - 2 * cos(a, b)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1.0  # a query with only unknown words stays a zero vector
        return vecs / norms


# --------------------------------------------------------------------------
# 3. Vector index (FAISS, with a numpy stand-in if faiss isn't installed)
# --------------------------------------------------------------------------


class VectorIndex:
    def __init__(self, vectors: np.ndarray) -> None:
        self.n = vectors.shape[0]
        try:
            import faiss

            # Exact search with (squared) Euclidean distance, as in the lab.
            self._index = faiss.IndexFlatL2(vectors.shape[1])
            self._index.add(vectors)
            self.backend = "faiss.IndexFlatL2"
        except ImportError:
            self._index = None
            self._vectors = vectors
            self.backend = "numpy (faiss not installed)"

    def search(self, queries: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        """Returns (squared L2 distances, doc ids), each shaped (n_queries, k)."""
        if self._index is not None:
            return self._index.search(queries, k)
        d = ((queries[:, None, :] - self._vectors[None, :, :]) ** 2).sum(-1)
        ids = np.argsort(d, axis=1)[:, :k]
        return np.take_along_axis(d, ids, axis=1), ids


# --------------------------------------------------------------------------
# 4. Engine: search + why-not
# --------------------------------------------------------------------------


def _cos(dist_sq: float) -> float:
    return round(float(1.0 - dist_sq / 2.0), 4)


@dataclass
class Ranking:
    order: list[int]          # doc ids, best first
    dist: dict[int, float]    # doc id -> squared L2 distance

    def rank_of(self, doc_id: int) -> int:
        return self.order.index(doc_id) + 1


class Engine:
    def __init__(self, docs: list[Doc] = DOCS) -> None:
        self.docs = docs
        self.embedder = Embedder([d["text"] for d in docs])
        self.index = VectorIndex(self.embedder.embed([d["text"] for d in docs]))

    # Ranking every doc lets us say "#14 of 48", not just "not in top 5".
    def _rank_many(self, queries: list[str]) -> list[Ranking]:
        D, I = self.index.search(self.embedder.embed(queries), self.index.n)
        return [
            Ranking([int(i) for i in ids], {int(i): float(d) for i, d in zip(ids, ds)})
            for ds, ids in zip(D, I)
        ]

    def _hit(self, r: Ranking, doc_id: int) -> dict:
        d = self.docs[doc_id]
        return {**d, "rank": r.rank_of(doc_id), "distance": round(r.dist[doc_id], 4), "cosine": _cos(r.dist[doc_id])}

    def search(self, query: str, k: int) -> list[dict]:
        r = self._rank_many([query])[0]
        return [self._hit(r, i) for i in r.order[:k]]

    def why_not(self, query: str, doc_id: int, k: int) -> dict:
        words = _words(query)

        # Candidate words to add: content words from the expected doc that the query lacks.
        have = {w.lower() for w in words}
        cands: list[str] = []
        for w in _words(self.docs[doc_id]["text"]):
            lw = w.lower().strip(".")
            if len(lw) > 3 and lw not in STOPWORDS and lw not in have and lw not in cands:
                cands.append(lw)
        cands = cands[:12]

        # One batched FAISS call for: the query, the query minus each word, the query plus each candidate.
        minus = [" ".join(words[:i] + words[i + 1 :]) for i in range(len(words))] if len(words) > 1 else []
        plus = [f"{query} {c}" for c in cands]
        full, *rest = self._rank_many([query, *minus, *plus])
        minus_r, plus_r = rest[: len(minus)], rest[len(minus) :]

        rank = full.rank_of(doc_id)
        cutoff_id = full.order[k - 1]
        my_cos, cutoff_cos = _cos(full.dist[doc_id]), _cos(full.dist[cutoff_id])

        # Leave-one-out attribution: how much does each word move the doc's cosine?
        attribution = [
            {
                "word": w,
                "delta_cosine": round(my_cos - _cos(r.dist[doc_id]), 4),  # > 0: the word pulls the doc closer
                "rank_without": r.rank_of(doc_id),
            }
            for w, r in zip(words, minus_r)
        ]

        suggestions = sorted(
            (
                {"word": c, "new_rank": r.rank_of(doc_id), "new_cosine": _cos(r.dist[doc_id])}
                for c, r in zip(cands, plus_r)
            ),
            key=lambda s: (s["new_rank"], -s["new_cosine"]),
        )
        suggestions = [s for s in suggestions if s["new_rank"] < rank][:5]

        blockers = [self._hit(full, i) for i in full.order[: min(rank - 1, k)]]
        blocker_topics: dict[str, int] = {}
        for b in blockers:
            blocker_topics[b["topic"]] = blocker_topics.get(b["topic"], 0) + 1

        return {
            "doc": self._hit(full, doc_id),
            "k": k,
            "in_top_k": rank <= k,
            "rank": rank,
            "total": self.index.n,
            "cosine": my_cos,
            "cutoff_cosine": cutoff_cos,
            "gap": round(cutoff_cos - my_cos, 4),
            "attribution": attribution,
            "suggestions": suggestions,
            "blockers": blockers,
            "verdict": _verdict(rank, k, my_cos, cutoff_cos, attribution, suggestions, blocker_topics, self.docs[doc_id]["topic"]),
        }


def _verdict(rank, k, my_cos, cutoff_cos, attribution, suggestions, blocker_topics, topic) -> str:
    """A plain-English summary, built only from the numbers above."""
    if rank <= k:
        return f"It is in the results at #{rank} (top {k})."
    parts = [f"It ranks #{rank}, so it misses the top {k} by {cutoff_cos - my_cos:.3f} cosine."]
    other = {t: n for t, n in blocker_topics.items() if t != topic}
    if other:
        t, n = max(other.items(), key=lambda kv: kv[1])
        if n >= 2:  # one stray result isn't a pattern
            parts.append(f"{n} of the results above it are from {t}, so the query is being read as that topic.")
    hurting = [a["word"] for a in attribution if a["delta_cosine"] < -0.005]
    if hurting:
        parts.append(f"Removing “{'”, “'.join(hurting[:3])}” would bring it closer.")
    if suggestions:
        s = suggestions[0]
        parts.append(f"Adding “{s['word']}” would move it to #{s['new_rank']}.")
    return " ".join(parts)
