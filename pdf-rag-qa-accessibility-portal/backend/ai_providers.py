"""
Pluggable embedding + answer providers.

- If WATSONX_APIKEY and WATSONX_PROJECT_ID are set, we use IBM watsonx.ai
  (Granite embeddings + Mistral), same models as the Coursera lab.
- Otherwise we fall back to a fully local mode (TF-IDF embeddings +
  extractive answers) so the app always runs on localhost with no keys.
"""
from __future__ import annotations

import os
import re
from typing import Protocol

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

WATSONX_URL = os.getenv("WATSONX_URL", "https://us-south.ml.cloud.ibm.com")
WATSONX_LLM_MODEL = os.getenv("WATSONX_LLM_MODEL", "mistralai/mistral-small-3-1-24b-instruct-2503")
WATSONX_EMBED_MODEL = os.getenv("WATSONX_EMBED_MODEL", "ibm/granite-embedding-278m-multilingual")

# Same prompt as the lab, plus a nudge to say "I don't know" instead of guessing.
QA_PROMPT = (
    "Answer the question based only on the following context. "
    "If the answer is not in the context, say you couldn't find it in the document.\n\n"
    "{context}\n\nQuestion: {question}"
)
SUMMARY_PROMPT = (
    "Write a clear 5-bullet summary of the document excerpts below. "
    "Use only what the excerpts say.\n\n{context}"
)


def watsonx_enabled() -> bool:
    return bool(os.getenv("WATSONX_APIKEY") and os.getenv("WATSONX_PROJECT_ID"))


# ---------- Embeddings ----------

class Embedder(Protocol):
    name: str
    def embed_documents(self, texts: list[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


class LocalTfidfEmbedder:
    """TF-IDF vectors fitted on one document's chunks. Good enough for keyword-ish questions."""
    name = "local-tfidf"

    def __init__(self) -> None:
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self.vectorizer.fit_transform(texts).toarray()

    def embed_query(self, text: str) -> np.ndarray:
        return self.vectorizer.transform([text]).toarray()[0]


class WatsonxEmbedder:
    """Granite embeddings via watsonx.ai (needs your own IBM Cloud API key + project id)."""
    name = "watsonx-granite"

    def __init__(self) -> None:
        from ibm_watsonx_ai.metanames import EmbedTextParamsMetaNames as P
        from langchain_ibm import WatsonxEmbeddings

        self.model = WatsonxEmbeddings(
            model_id=WATSONX_EMBED_MODEL,
            url=WATSONX_URL,
            project_id=os.environ["WATSONX_PROJECT_ID"],
            apikey=os.environ["WATSONX_APIKEY"],
            # The lab used 3 here, which only embeds the first 3 tokens of each chunk.
            # 512 lets the model actually see the chunk.
            params={P.TRUNCATE_INPUT_TOKENS: 512},
        )

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return np.array(self.model.embed_documents(texts))

    def embed_query(self, text: str) -> np.ndarray:
        return np.array(self.model.embed_query(text))


def make_embedder() -> Embedder:
    return WatsonxEmbedder() if watsonx_enabled() else LocalTfidfEmbedder()


# ---------- Answering ----------

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def _sentences(texts: list[str]) -> list[str]:
    out: list[str] = []
    for t in texts:
        for s in _SENTENCE_SPLIT.split(" ".join(t.split())):
            if len(s) > 30:
                out.append(s.strip())
    return out


def _top_sentences(sentences: list[str], query: str | None, k: int) -> list[str]:
    """Rank sentences by similarity to the query (or to the whole text, for summaries)."""
    if not sentences:
        return []
    vec = TfidfVectorizer(stop_words="english")
    matrix = vec.fit_transform(sentences)
    target = vec.transform([query]).toarray()[0] if query else np.asarray(matrix.mean(axis=0)).ravel()
    scores = np.asarray(matrix @ target).ravel()
    best = sorted(np.argsort(scores)[::-1][:k])  # keep original order so it reads naturally
    return [sentences[i] for i in best if scores[i] > 0]


class LocalExtractiveAnswerer:
    name = "local-extractive"

    def answer(self, question: str, contexts: list[str]) -> str:
        picks = _top_sentences(_sentences(contexts), question, k=3)
        if not picks:
            return "I couldn't find that in the document."
        return " ".join(picks)

    def summarize(self, contexts: list[str]) -> str:
        picks = _top_sentences(_sentences(contexts), None, k=5)
        return "\n".join(f"• {s}" for s in picks) or "The document doesn't have enough text to summarize."


class WatsonxAnswerer:
    name = "watsonx-mistral"

    def __init__(self) -> None:
        from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as G
        from langchain_ibm import WatsonxLLM

        self.llm = WatsonxLLM(
            model_id=WATSONX_LLM_MODEL,
            url=WATSONX_URL,
            project_id=os.environ["WATSONX_PROJECT_ID"],
            apikey=os.environ["WATSONX_APIKEY"],
            params={G.MAX_NEW_TOKENS: 400, G.TEMPERATURE: 0.3},
        )

    def answer(self, question: str, contexts: list[str]) -> str:
        return self.llm.invoke(QA_PROMPT.format(context="\n\n".join(contexts), question=question)).strip()

    def summarize(self, contexts: list[str]) -> str:
        return self.llm.invoke(SUMMARY_PROMPT.format(context="\n\n".join(contexts))).strip()


def make_answerer():
    return WatsonxAnswerer() if watsonx_enabled() else LocalExtractiveAnswerer()
