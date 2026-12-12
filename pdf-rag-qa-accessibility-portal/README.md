# PDF Accessibility & Q&A Portal

One upload, two tabs:

1. **Accessibility preview**: see a PDF's tags as live semantic HTML, the way a screen reader and "export to HTML" will see them. No more previewing page by page in Equidox, or guessing in Acrobat.
2. **Ask & summarize**: the RAG chatbot from the IBM RAG lab, with page citations.

## Accessibility preview

A tagged PDF has a structure tree (`H1`, `P`, `Table > TR > TH/TD`, `Figure` with alt text...). It's the PDF's DOM. This portal treats it like React treats the DOM:

- **Tag tree**: the structure tree, like the Elements panel in DevTools. Custom tags show their RoleMap (`<Heading1 → H1>`).
- **HTML preview**: the tree rendered as real HTML elements (`<h1>`, `<table>`, `<th scope="col">`, `<figure aria-label>`), with "Show tags" outlines. Click anything to select it everywhere.
- **Screen reader order**: what NVDA/JAWS would announce, top to bottom ("Heading level 3", "Graphic, no alt text", "Header, row 1 col 2"). Easy for a product owner to read without a screen reader.
- **Checks**, in the spirit of Acrobat's checker: untagged PDF or untagged text, missing language/title, figures without alt text, tables without TH, rows with uneven cell counts, grids laid out like a table but not tagged as one, skipped heading levels, LI outside L, empty links, unmapped custom tags.
- **Human review**: a note box on every tag for proposed alt text, table descriptions, or "change this in Acrobat" instructions. Notes are saved in the browser and exported with the issues as a Markdown remediation checklist.
- **Compare versions**: upload the remediated PDF and get a diff of the tag tree (like React's reconciliation), errors before → after, and which issues were fixed or newly introduced.

It never edits the PDF. Fixes are still made through tags in Acrobat/Equidox.

```mermaid
flowchart LR
    PDF[Tagged PDF] --> S[Structure tree<br/>StructTreeRoot + RoleMap]
    PDF --> M[Page content<br/>text per MCID]
    S --> T[Tag tree JSON<br/>tags + text in reading order]
    M --> T
    T --> C[Checks<br/>alt text, tables, headings, lists]
    T --> UI1[Tag tree panel]
    T --> UI2[Live semantic HTML<br/>React createElement]
    T --> UI3[Screen reader order]
    C --> UI4[Issues + human notes<br/>export checklist]
    T2[Remediated PDF tag tree] --> D[Tree diff]
    T --> D
    D --> UI5[Before/after view]
```

### How this differs from today's tools

| Tool | What you get | Gap |
| --- | --- | --- |
| Adobe Acrobat Pro | Tags panel + Accessibility Checker | No live HTML view of the tags; the checker says "failed" without showing what a reader hears |
| Equidox | HTML preview | Page-by-page preview you have to refresh by hand |
| PAC (PDF Accessibility Checker) | Detailed PDF/UA report + screen reader preview | Windows desktop app; no web sharing with a PO, no version diff, no notes |
| This portal | Tree, live HTML, reading order, checks, notes and a before/after diff in one web page | Checks are a subset of PDF/UA; final sign-off still uses Acrobat/PAC |

## Ask & summarize (RAG)

It takes the lab's Gradio app and splits it into a real frontend and backend:

| Lab (Gradio)                          | This portal                                                    |
| ------------------------------------- | -------------------------------------------------------------- |
| `gr.Interface` UI                     | React + TypeScript (Vite) with drag-and-drop and Q&A history   |
| One Python function does everything   | FastAPI backend with `/api/documents`, `/api/ask`, `/summary`  |
| Rebuilds the vector DB on every question | Indexes the PDF once on upload, reuses it for every question |
| Chroma                                | Small in-memory vector store (cosine similarity, numpy)        |
| watsonx only (`skills-network` project) | Runs locally with no key, or on watsonx with your own key    |
| Answer only                           | Answer + page citations + one-click summary                    |

## How it works

```mermaid
flowchart LR
    U[You in the browser] -->|drop PDF| FE[React + TS frontend<br/>localhost:5173]
    FE -->|POST /api/documents| BE[FastAPI backend<br/>localhost:8000]
    BE --> L[Load PDF<br/>pypdf, page by page]
    L --> S[Split into chunks<br/>1000 chars, 50 overlap]
    S --> E{API key set?}
    E -->|no| T[TF-IDF vectors<br/>local]
    E -->|yes| G[Granite embeddings<br/>watsonx.ai]
    T --> V[(In-memory<br/>vector store)]
    G --> V
    U -->|ask a question| FE
    FE -->|POST /api/ask| BE
    BE -->|top 4 chunks by cosine| V
    V --> A{API key set?}
    A -->|no| X[Extractive answer<br/>best matching sentences]
    A -->|yes| M[Mistral on watsonx.ai<br/>lab prompt]
    X --> R[Answer + page sources]
    M --> R
    R --> FE
```

## Run it on localhost

You need Python 3.10+ and Node 20+. Use two terminals in VS Code.

**Terminal 1: backend**

```bash
cd pdf-rag-qa-accessibility-portal/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Terminal 2: frontend**

```bash
cd pdf-rag-qa-accessibility-portal/frontend
npm install
npm run dev
```

Open http://localhost:5173. API docs are at http://localhost:8000/docs.

Already ran it before? Re-run `pip install -r requirements.txt` to pick up `pdfminer.six` (tag tree) and `cryptography` (encrypted PDFs).

**Test PDFs:** use made-up forms, never client documents. An easy way to make one is to save any HTML page as PDF from Chrome (Chrome writes tags automatically), then remediate a copy to test Compare versions.

## Local mode vs watsonx mode

- **Local mode (default):** no API key. Retrieval uses TF-IDF and answers are the most relevant sentences pulled straight from the PDF. Good for demos and learning the flow, but it doesn't write new sentences.
- **watsonx mode:** the same models as the lab (Granite embeddings + Mistral Small). The lab's `project_id="skills-network"` only works inside Coursera, so you need your own IBM Cloud API key and watsonx project ID.

```bash
cd backend
pip install -r requirements-watsonx.txt
cp .env.example .env   # then fill in WATSONX_APIKEY and WATSONX_PROJECT_ID
```

Restart the backend. The badge at the top of the page switches to "IBM watsonx.ai".

## One fix from the lab

The lab sets `TRUNCATE_INPUT_TOKENS: 3`, so the embedding model only sees the first 3 tokens of each chunk. That makes retrieval close to random. This portal uses 512.

## Project layout

```
pdf-rag-qa-accessibility-portal/
├── backend/
│   ├── main.py          # FastAPI routes
│   ├── pdf_accessibility.py # tag tree, text per MCID, checks, version diff
│   ├── rag_pipeline.py      # load -> split -> embed -> store -> retrieve
│   ├── ai_providers.py      # local vs watsonx embeddings and answers
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    └── src/
        ├── App.tsx              # upload + tabs
        ├── api.ts               # typed API client
        ├── accessibility/       # TagTree, SemanticPreview, ReadingOrderView, IssuesList, NodeDetails, CompareView
        └── components/          # UploadZone, AskPanel, AnswerCard
```

## Ideas for next steps

- Multiple PDFs at once, with answers that say which file they came from
- Stream answers token by token
- Highlight the cited passage inside a PDF preview
- Save indexes to disk (Chroma or SQLite) so uploads survive a restart

## Concepts from the Coursera lab

PDF loading, recursive character text splitting, embeddings, vector search, retrieval chain with a "context only" prompt, and watsonx.ai models.
