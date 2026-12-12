# Idea Timeline

**Built:** 2026-12-11 · self-directed build (no new lab file that day) · uses RAG retrieval concepts from the IBM RAG labs

Follow ideas through **every version of a document**. You type a few ideas in plain words (*"offline trail maps"*, *"delete account and personal data"*). Idea Timeline runs each one as a retrieval query against every saved version (git commits, drafts, pasted snapshots) and draws an **ideas × versions map**:

- **colour**: how firmly that version commits to the idea (**must**, **should**, **stated**, **maybe / nice-to-have**, **out of scope**)
- **glyph**: what changed since the previous version

| Event | Meaning |
| --- | --- |
| ● Introduced | First version that states the idea |
| ↓ Softened / ↑ Firmed up | Commitment changed (*must → should → nice-to-have*, or back up) |
| ⊘ Ruled out | Still mentioned, but now as *out of scope / won't / deferred* |
| ⇄ Moved | Same wording, different section |
| ✎ Reworded | Still there, but most words changed |
| ✕ Removed | Was stated, now nothing in the version matches |
| ↺ Came back | Stated again after being missing |

Click an idea to see its story as a timeline, with a word diff at every change and the commit message for each version. The exact sentence is highlighted in that version's full text. If an idea was dropped, a **Copy wording** button gives you back its last *committed* wording, so you can restore it.

It answers questions that version history makes painful today: *"When did offline mode go from a must to a nice-to-have, and in which commit?"*, *"Did anyone decide to drop screen-reader support, or did it vanish in a restructure?"*

## Request flow

```mermaid
flowchart LR
    S[Source picker<br/>sample · git file · paste] -->|POST /api/git<br/>repo + file| G[git_history.py<br/>git log --follow<br/>git show commit:path]
    G -->|versions oldest → newest| UI
    S -->|sample / pasted versions| UI[React app :5200]
    UI -->|debounced POST /api/analyze<br/>versions + ideas + bar| API[FastAPI :8030]
    API --> C[Chunk every version<br/>heading-aware bullets/paragraphs<br/>+ sentences with offsets]
    C --> SC[Score ideas × all passages<br/>TF-IDF words + char n-grams<br/>+ MiniLM if installed]
    SC --> L[Per version: best passage<br/>above bar? → best sentence]
    L --> CM[Commitment classifier<br/>must / should / maybe / out of scope]
    CM --> E[Compare with previous version<br/>introduced · softened · moved ·<br/>reworded · removed · returned]
    E -->|grid + diffs + summaries| UI
    UI --> H[Heatmap] & LC[Lifecycle timeline] & VT[Version text<br/>with highlight]
```

## How this differs from what's on the market today

| Closest tools | What they do | What's different here |
| --- | --- | --- |
| [sgit](https://github.com/karandevhub/sgit), [git-semantic](https://docs.rs/crate/git-semantic/1.1.0), [Spelungit](https://haacked.com/archive/2025/09/29/announcing-spelungit/), [git-search](https://github.com/forjd/git-search) | Semantic search over **commit messages / diffs**: returns a list of matching commits | Tracks an idea's **presence and strength in the document itself** at every version, and labels *how* it changed, even when the commit message never mentions it |
| `git log -S` / `-G` (pickaxe) | Commits where an exact string or regex was added/removed | Matches by meaning (and fuzzy n-grams), so a reworded idea stays one row; also catches *softening* without the idea leaving |
| Google Docs / Word / Confluence / SharePoint version history, macOS Versions | Browse versions one at a time. [Confluence](https://jira.atlassian.com/browse/CONFSERVER-1281) and [SharePoint](https://techcommunity.microsoft.com/discussions/sharepoint_general/search-content-from-version-history-versions/815920) search only the latest version; [macOS can't search old versions at all](https://eclecticlight.co/2026/05/25/how-to-search-document-versions/) | Searches *all* versions at once and shows the result as one map |
| [SpecMem SpecDiff](https://superagenticai.github.io/specmem/user-guide/specdiff), requirements tools (Jama, DOORS, patents on point-in-time requirement tracking) | Timelines of **structured** requirements with IDs | Works on plain prose and bullets with no IDs; the "requirement" is whatever idea you type |
| Research agent that traces one requirement's history ([arXiv 2602.04726](https://arxiv.org/pdf/2602.04726)) | An LLM writes a text answer about one requirement's evolution | Deterministic, instant, no LLM; many ideas side by side; shows commitment level and the exact sentences |

**Partly novel, to be honest:** semantic git search exists, and requirement history exists for structured requirement databases. What I couldn't find as a product or common demo is the combination here: an ideas × versions map over unstructured documents, a **commitment-strength** dimension (must → should → maybe → out of scope), and the explicit lesson that **similar is not the same as committed**: "Offline maps are out of scope" is the *best* retrieval match for "offline maps", yet it says the opposite.

## RAG / lab concepts used

| Concept (IBM RAG labs) | Here |
| --- | --- |
| Chunking documents for retrieval (RAG chatbot lab) | `idea_analyzer.chunk_version()`: one passage per bullet or paragraph, section heading prefixed ("contextual chunk headers"), sentence offsets kept for citations |
| TF-IDF vs embeddings (Semantic Similarity with FAISS lab) | `Scorer`: word TF-IDF (tiny stemmer) + character 3–5-gram TF-IDF; MiniLM embeddings blended in when installed (hybrid search) |
| Cosine similarity + top-k with a cut-off | best passage per version, kept only if above the relevance bar (slider) |
| Grounded answers with citations | every cell links to the exact sentence and passage it came from |
| Caching embeddings | `Embedder.cache`: versions repeat ~90% of their sentences, so each unique sentence is embedded once |

**Scoring modes.** Without `fastembed` it runs in **lexical** mode: fast, no downloads, and good on the sample (lowest true match 0.32, highest false match 0.21, default bar 0.25). It only matches words and word pieces, though, so an idea reworded with entirely new vocabulary (*"works with no signal"* → *"usable in dead zones"*) can look **removed**. Install `fastembed` and the header switches to **Hybrid: MiniLM + TF-IDF**, which handles paraphrases. Its default bar (0.42) is a starting guess I couldn't calibrate tonight because the model download was blocked where I tested. Try the sample, then adjust the slider.

## Run on localhost

Two terminals, from this folder (`document-idea-timeline/`):

**Backend: http://localhost:8030 (API docs at /docs)**
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# optional, for MiniLM embeddings (~90 MB model download on first start):
pip install -r requirements-embeddings.txt
uvicorn main:app --port 8030 --reload
```
To force lexical mode with fastembed installed: `IDEATL_EMBEDDER=lexical uvicorn main:app --port 8030`.

**Frontend: http://localhost:5200**
```bash
cd frontend
npm install
npm run dev
```

No API keys needed.

### Things to try

1. **Sample spec** loads first. Click the ⊘ cell for *offline trail maps* in v6: the passage is the best match in that version, but the classifier marks it *out of scope*. The lifecycle shows the slide from must (v1) to should (v4) to nice-to-have (v5) to out of scope (v6) to gone (v7), with a word diff at each step.
2. *Screen reader support* shows ✕ in v4 (lost in a "restructure" commit) and ↺ in v7. That's the "did anyone decide this?" question.
3. Add your own idea, e.g. *"alert when a hiker is overdue"*. It appears in v6.
4. **File in git** → repository `../..` (this repo, relative to `backend/`) and file `README.md`. Track *"RAG Q&A with citations"* or *"accessibility"* across your own commits. Any git repo on your Mac works, e.g. a design doc in `docs/`.
5. **Paste versions**: separate versions with lines like `=== v1 ===` (the box is pre-filled with the current versions as an example).

## Files

```
backend/
  main.py          FastAPI routes: /api/info, /api/sample, /api/git, /api/analyze
  idea_analyzer.py chunking, TF-IDF + optional MiniLM scoring, commitment classifier, lifecycle events
  git_history.py   reads a file's committed versions (git log --follow + git show), read-only
  sample_spec.py   8 versions of a fictional hiking-app spec + 5 ideas
frontend/src/
  App.tsx                       state, debounced analysis, selection
  api.ts                        typed API client and response types
  events.ts                     labels/glyphs/colours for events and commitment levels
  paste.ts                      parse "=== label ===" pasted versions
  useDebounced.ts               debounce hook
  components/SourcePicker.tsx   sample / git / paste tabs
  components/IdeaList.tsx       editable list of ideas
  components/Heatmap.tsx        ideas × versions grid + legend
  components/Lifecycle.tsx      one idea's story: events, diffs, "copy last committed wording"
  components/VersionText.tsx    full text of a version with the matched sentence highlighted
```

## Limits

- The commitment classifier is a short list of regexes (`COMMITMENT_RULES` in `idea_analyzer.py`): *must/shall/will*, *should/aim to*, *may/nice-to-have/later*, *out of scope/won't/deferred*. It's easy to extend for your team's wording, but it can misread sentences like *"Users may delete their account"*, which is a permission, not a "maybe".
- One best sentence per idea per version: if a version states the idea twice with different strengths, only the closest match is shown.
- The git reader takes the last N commits of one file (default 15, max 40), skipping binary or very large versions.
- If `fastembed` is installed but the model can't download, the backend retries for about 40 seconds at start-up, then falls back to lexical mode.
