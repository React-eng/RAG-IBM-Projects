# IBM RAG Certification Projects

Portfolio projects built alongside IBM's **RAG** courses on Coursera (*Advanced RAG with Vector Databases and Retrievers* and related labs). Each lab's ideas become a small working app with a **React + TypeScript** frontend, a **Python FastAPI** backend, and an AI/RAG piece (chunking, embeddings, vector search, retrieval + generation).

Every project lives in its own folder and runs on its own ports, so you can run several at once. Each folder has a README with a flow diagram, a "how this differs from existing tools" section, and the exact run commands.

## Projects

| Date | Project | Lab it builds on | What you can do | Ports |
| --- | --- | --- | --- | --- |
| 2026-12-08 | [PDF Accessibility & Q&A Portal](pdf-rag-qa-accessibility-portal/) | RAG chatbot for PDF Q&A | Upload a PDF, ask questions with page citations, get a summary; preview its accessibility tags as live HTML, screen-reader order, checks and a before/after diff | API 8000 · UI 5173 |
| 2026-12-09 | [Why-Not Search](faiss-why-not-search-explainer/) | Semantic Similarity with FAISS | Semantic search with FAISS, then pin the post you expected and see its rank, which query words push it away, and which words would lift it | API 8010 · UI 5180 |
| 2026-12-10 | [Live Doc Tests](live-doc-retrieval-tests/) | Self-directed (RAG chunking + TF-IDF/embedding retrieval) | Write questions + expected facts for a help article; every edit re-runs them through RAG retrieval and flags pass, conflicting numbers, buried or missing facts, with an edit log that shows which change broke which test | API 8020 · UI 5190 |
| 2026-12-11 | [Idea Timeline](document-idea-timeline/) | Self-directed (RAG chunking + TF-IDF/embedding retrieval) | Track ideas across every version of a document (git history, drafts or pasted snapshots): see when each was introduced, softened from must to nice-to-have, ruled out, moved or silently removed, with word diffs and the last committed wording to restore | API 8030 · UI 5200 |

## Layout

```
pdf-rag-qa-accessibility-portal/   build it: PDF upload, RAG Q&A with page citations, accessibility preview
faiss-why-not-search-explainer/    debug it: FAISS semantic search + "why isn't my result in the top-k?"
live-doc-retrieval-tests/          test it: can each answer actually be retrieved from the document?
document-idea-timeline/            trust it carefully: track ideas across every version of a document
```

Each folder is a self-contained project with its own `frontend/` (React + TypeScript, Vite), `backend/` (Python FastAPI), README and ports, so any one of them can be cloned and run on its own. The table above lists them in the order they were built.

## Ground rules for this repo

- New ideas go in **new folders**. Working projects are never deleted or rewritten.
- No API keys in code: keys go in a local `.env` (git-ignored), and every project has a no-key fallback.
- Course lab code stays on my machine (`coursera-labs/` is git-ignored); only my own projects are published.
