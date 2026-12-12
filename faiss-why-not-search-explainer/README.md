# Why-Not Search

**Lab:** IBM RAG · *Semantic Similarity with FAISS* (2026-12-09)

A semantic search page built on FAISS that also answers the question every RAG builder eventually asks: **"why isn't the result I expected in the top-k?"**

Type a query and you get the nearest posts from a FAISS index. Then pick the post you *expected* to see. The right-hand panel shows:

- **Where it landed:** "#13 of 48", plus a gauge of its cosine similarity against the top-k cut-off.
- **What each query word does to it:** each word is removed in turn and the search is re-run (leave-one-out attribution). Green words pull the document closer and red words push it away. Click a chip to remove that word.
- **Words that would lift it:** words from the expected document that, if added to the query, would move it up, with the new rank. Click one to add it.
- **What's beating it:** the results ranked above it, and a plain-English verdict built only from those numbers.

Everything updates as you type.

## Request flow

```mermaid
flowchart LR
    U[Search bar<br/>React + TS] -->|GET /api/search?q&k| API[FastAPI :8010]
    U -->|POST /api/why-not<br/>query, doc_id, k| API
    API --> E[Embedder<br/>MiniLM via fastembed<br/>or LSA fallback]
    E -->|unit vectors| F[(FAISS IndexFlatL2<br/>48 posts)]
    F -->|full ranking| W[Why-not explainer]
    W --> A[Leave-one-out<br/>word attribution]
    W --> S[Add-a-word<br/>suggestions]
    W --> B[Blockers + verdict]
    A & S & B --> API
    F -->|top-k| API
    API --> U
```

For the why-not panel, the query, each "query minus one word" and each "query plus one word" are embedded and searched in **one batched FAISS call**.

## How this differs from what's on the market today

| Tool | What it gives you | Gap this fills |
| --- | --- | --- |
| Keyword-vs-semantic demos (KodeKloud RAG course, many blog posts) | The two result lists side by side | Shows *what* came back, not why a specific document didn't |
| Elastic kNN troubleshooting, MongoDB Atlas `explain` | Query plans, index settings, timing | Explain the *engine*, not one missing document's rank and the words responsible |
| Qdrant / Weaviate consoles | Scores for the results returned | Nothing about documents outside the top-k |
| RAG eval tools (Ragas, Arize Phoenix) | Recall@k / precision metrics over a test set | Aggregate numbers, not an interactive per-query "what would fix this" |

**Partly novel, to be honest:** leave-one-out attribution is a known explainability trick, and Elastic and Mongo have explain tooling. What I couldn't find as a product or common demo is the combination: pin an expected document, see its exact rank and its gap to the cut-off, get word-level push/pull and "add this word → #1" suggestions, all live while you type.

## Lab concepts used

| Lab | Here |
| --- | --- |
| Preprocess text (lowercase, strip punctuation) | `search_engine._clean()` |
| Universal Sentence Encoder via `tensorflow_hub` | all-MiniLM-L6-v2 via `fastembed` (ONNX, no TensorFlow/PyTorch). Same idea, a lighter model |
| `faiss.IndexFlatL2` + `index.search()` | `VectorIndex`, the same exact L2 index |
| 20 Newsgroups | 48 original short posts in 6 newsgroup-style topics (`sample_posts.py`), so it runs offline |
| L2 distance | Vectors are normalised, so `cosine = 1 − L2² / 2`. Both are shown (hover a score) |

**Embedding modes.** With `fastembed` installed and internet on the first start, it uses MiniLM (real semantic matches: "metal screech when I hit the pedal" ≈ "brakes"). Without it, it falls back to **LSA** (TF-IDF → SVD), which only knows the corpus vocabulary, so results look more keyword-like. The pill in the header says which mode is active. Comparing the two modes is a good way to see what embeddings add.

## Run on localhost

Two terminals, from this folder (`faiss-why-not-search-explainer/`):

**Backend: http://localhost:8010 (API docs at /docs)**
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-embeddings.txt
uvicorn main:app --port 8010 --reload
```
The first start downloads the MiniLM model (~90 MB) once. To skip it and use LSA: `WHYNOT_EMBEDDER=lsa uvicorn main:app --port 8010`.

**Frontend: http://localhost:5180**
```bash
cd frontend
npm install
npm run dev
```

Try it with the default query `car brakes squeaking` and top 3, then pick *"Every time I hit the pedal hard on the highway…"* as the expected post.

## Files

```
backend/
  main.py        FastAPI routes: /api/info, /api/docs, /api/search, /api/why-not
  search_engine.py  preprocessing, embeddings, FAISS index, why-not explainer
  sample_posts.py   sample posts
frontend/src/
  App.tsx                     state, debounced search, request cancelling
  api.ts                      typed API client
  components/ResultList.tsx   top-k results with cosine bars
  components/ExpectedPicker.tsx  choose the post you expected
  components/WhyNotPanel.tsx  rank, gauge, word chips, suggestions, blockers
```

No API keys needed.
