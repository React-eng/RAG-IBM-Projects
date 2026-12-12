# Live Doc Tests

**Built:** 2026-12-10 · self-directed build (no new lab file that day) · uses RAG retrieval concepts from the IBM RAG labs

Unit tests for a help article. You write the questions readers will ask, plus the facts a correct answer must contain (*"How many days do I have to return an item?" → `30 days`*). While you edit the draft, every question is run through the same retrieval step a RAG support chatbot would use on this page, and each test goes green or red **as you type**.

Each test gets one status:

| Status | Meaning |
| --- | --- |
| **Pass** | Retrieval finds the right passage and it contains every expected fact |
| **Conflict** | Passes, but another passage relevant to the question gives a *different number for the same thing* (30 days here, 45 days in the FAQ) |
| **Buried** | The fact *is* in the draft, but not in the passage retrieval picks for this question, so a reader or chatbot looking in the obvious place misses it |
| **Missing fact** | The right section is found, but the draft never states the fact |
| **No answer** | Nothing in the draft is relevant enough to the question |

Click a test to highlight, in the draft, the retrieved passage, the sentence a reader would see as the answer, any competing number, and where a buried fact actually sits.

The **edit log** works like CI history, per edit instead of per commit: when an edit flips a test from pass to fail (or back), it records what you removed/added and which tests it broke or fixed, with **Undo this edit** on the latest one.

## Request flow

```mermaid
flowchart LR
    E[Draft editor<br/>React + TS] -->|debounced 350 ms<br/>POST /api/run<br/>draft, tests, bar| API[FastAPI :8020]
    API --> C[Chunker<br/>heading-aware passages<br/>with char offsets]
    C --> S[Scorer<br/>TF-IDF words + char n-grams<br/>+ MiniLM if installed]
    S --> R[Retrieve top-k<br/>above relevance bar]
    R --> A[Assert facts<br/>pass / buried / missing / no answer]
    R --> K[Conflict check<br/>same unit, different number<br/>in other relevant passages]
    A & K --> X[Answer sentence + explanation]
    X --> API
    API -->|statuses + highlight spans| E
    E --> L[Edit log<br/>diff previous vs current draft<br/>which tests broke / got fixed]
```

## How this differs from what's on the market today

| Closest tools | What they do | What's different here |
| --- | --- | --- |
| [LongProbe](https://endevsols.github.io/LongProbe), Ragas, RAG regression suites | "Golden questions" run in CI after you change the *pipeline* (chunking, embedder) | Runs on every keystroke while you *write the document*, and blames individual edits |
| [GitBook content gaps](https://gitbook.com/docs/~gitbook/embed/page/analytics/content-gaps), Intercom/Zendesk gap reports | Daily batch: which real customer questions the published docs don't answer | Before publishing, in the editor, with the exact passage and fact highlighted |
| [Document360 "docs as evals"](https://document360.com/blog/docs-as-evals/), [Mintlify agent-readiness guide](https://learn.mintlify.com/courses/agent-friendly-content/test-agent-readiness) | Advice: keep a question set and re-ask your chatbot after changes (manual) | Automated, deterministic, and no LLM call, so it's instant and repeatable |
| Genesys / knowledge-base "test this article" panels | Ask one question, get a confidence score | A whole suite at once, with expected facts, conflicts and buried-fact detection |
| SEO writing tools (Clearscope, Surfer, Frase) | Live keyword/topic coverage while writing | Checks that a *specific fact* is *retrievable for a specific question*, not term coverage |

**Partly novel, to be honest:** golden-question regression testing for RAG is an established idea, and doc-gap analytics exist. What I couldn't find as a product or common demo is that idea moved *into the writing loop*: live pass/fail per question while typing, the "buried" status (fact present but not retrievable where readers look), cross-passage number conflicts, and per-edit blame with undo.

## RAG / lab concepts used

| Concept (IBM RAG labs) | Here |
| --- | --- |
| Chunking documents for retrieval (RAG chatbot lab) | `doc_test_runner.chunk_draft()`: paragraphs, split at ~60 words, with section headings prefixed ("contextual chunk headers") |
| TF-IDF representations (FAISS lab compared them with embeddings) | `doc_test_runner.lexical_scores()`: word TF-IDF with a tiny stemmer + character 3–5-gram TF-IDF |
| Sentence embeddings + cosine similarity | optional MiniLM via `fastembed`, blended 70/30 with TF-IDF (hybrid search) |
| Top-k retrieval with a similarity cut-off | `Runner._check()`: top-2 passages above the relevance bar (slider in the UI) |
| Grounded answers with citations | the "answer sentence" and the highlighted passage are the citation a chatbot would give |

**Scoring modes.** Without `fastembed` it runs in **lexical** mode: fast and dependency-light, but it only matches words, so *"How long do I have to return something?"* won't find *"within 30 days"*. Install `fastembed` and the header pill switches to **Hybrid: MiniLM + TF-IDF**, which handles paraphrases like that. Trying the same question in both modes is a good way to see what embeddings add. (MiniLM scores run higher, so that mode uses a higher default bar: 0.30 instead of 0.12.)

## Run on localhost

Two terminals, from this folder (`live-doc-retrieval-tests/`):

**Backend: http://localhost:8020 (API docs at /docs)**
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# optional, for MiniLM embeddings (~90 MB model download on first start):
pip install -r requirements-embeddings.txt
uvicorn main:app --port 8020 --reload
```
To force lexical mode with fastembed installed: `DOCTESTS_EMBEDDER=lexical uvicorn main:app --port 8020`.

**Frontend: http://localhost:5190**
```bash
cd frontend
npm install
npm run dev
```

No API keys needed.

### Things to try with the sample

1. The sample loads at **5/8 passing**. Click *"How many days do I have to return an item?"*: it's a **Conflict**, because the FAQ says 45 days. Delete that FAQ sentence and it turns green.
2. Click *"How long does a repair take?"*, then cut *"Most repairs take about 3 weeks."* and paste it at the end of the Gift cards section. The test goes **Buried**, the yellow mark shows where the fact went, and the edit log says your edit broke it. Click **Undo this edit**.
3. *"Is there a fee to fix a broken zipper?"* is **Missing fact**: add *"Zipper repairs cost $15."* under Repairs.
4. Drag the relevance bar to see how the cut-off changes what counts as "found".

## Files

```
backend/
  main.py        FastAPI routes: /api/info, /api/sample, /api/run
  doc_test_runner.py  chunking, TF-IDF + optional MiniLM scoring, fact/conflict checks, statuses
  sample_article.py   sample draft (a fictional outdoor store's returns policy) + tests
frontend/src/
  App.tsx                     state, debounced runs, edit-log bookkeeping
  api.ts                      typed API client and response types
  diff.ts                     prefix/suffix diff that describes one edit
  useDebounced.ts             debounce hook
  components/DraftEditor.tsx  textarea with a highlight backdrop behind it
  components/TestCard.tsx     one test: status, facts, explanation, quotes
  components/AddTestForm.tsx  add a question + expected facts
  components/EditLog.tsx      which edits broke / fixed which tests, with undo
```

## Limits

- Fact matching is literal (case- and spacing-insensitive): `30 days` doesn't match `thirty days`.
- The conflict check compares numbers with the same unit (`$`, `day`, `week`, `%`…), so it catches stale numbers, not contradictions in words. A flagged conflict may be a legitimate exception (the sample's holiday rule); it's a prompt to check, not a verdict.
- The edit log describes the change between two test runs. Typing in one place gives a clean "removed/added"; a cut-and-paste across sections shows as one larger change.
