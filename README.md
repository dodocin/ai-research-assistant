# AI Research Radar

A personal reading desk for AI news and research. It pulls in new lab posts and
papers on its own, takes any PDF or link you drop in, and lets you read each one
with a chat beside it **that answers only from that document and cites the page.**

> Status: **M5 — automatic ingestion (sources + review inbox).** Building in public, milestone by milestone.

## Why

Most AI reading tools either summarise without showing their work, or answer
from the model's memory and quietly make things up. The Radar is built the other
way round: it retrieves the actual passages, answers only from them, and proves
each claim with a page number — or tells you the answer isn't in the document.
Along the way it's a full tour of the things that make an AI product real:
retrieval, document extraction, pipelines, evals, tracing and cost.

## How it works

```
Ingest → Extract → Chunk & embed → Retrieve → Answer (with citations) → Read
                                                  │
                                          Trace + evaluate every call
```

1. **Ingest** — a PDF, URL, arXiv paper or RSS item arrives; the raw file is stored.
2. **Extract** — text is pulled out page by page, with title, source, date, authors.
3. **Chunk & embed** — pages become passages that remember their page number,
   embedded into pgvector.
4. **Retrieve** — your question is embedded; the closest passages come back.
5. **Answer** — Claude answers only from those passages and returns citations
   (document, page, passage). If the answer isn't there, it says so.
6. **Trace & evaluate** — every model call is logged with cost and latency; an
   eval set checks quality on every change.
7. **Read** — the reader shows the document with a chat beside it; clicking a
   citation jumps to the page and highlights the passage.

## Tech stack

| Layer          | Choice                                                        |
| -------------- | ------------------------------------------------------------- |
| Backend        | FastAPI + Pydantic v2 (Python 3.12, uv, ruff, mypy, pytest)   |
| Database       | Postgres 16 + pgvector, SQLAlchemy 2, Alembic migrations      |
| Extraction     | PyMuPDF (page numbers), trafilatura (clean web text)          |
| Feeds          | feedparser (RSS), arXiv API via httpx                         |
| Models         | Claude (grounded answers), Gemini Flash (tagging/summaries), embeddings behind an interface |
| Frontend       | Next.js (App Router), TypeScript, Tailwind, shadcn/ui, react-pdf |
| Streaming      | Server-sent events from FastAPI                               |
| Evals / Tracing| pytest-style eval runner + golden set; own `traces` table    |
| Local dev      | docker-compose (Postgres + pgvector)                          |

## Repo layout

```
ai-research-assistant/
  api/      # Python backend: FastAPI app, radar CLI, Alembic migrations, tests
  web/      # Next.js reader and library
  docker-compose.yml
  CLAUDE.md # working agreement / guardrails
  .github/workflows/  # CI: lint, type-check, test
```

## Quick start

```bash
# 1. Database (Postgres 16 + pgvector)
docker compose up -d

# 2. Backend
cd api
uv sync
uv run alembic upgrade head          # enables pgvector; runs migrations
uv run uvicorn radar.main:app --reload   # http://localhost:8000  (GET /health)
uv run pytest

# Ingest a PDF, build its search index, then search it (M2)
uv run radar ingest path/to/paper.pdf
uv run radar index 1                  # chunk + embed (first run downloads the model)
uv run radar search 1 "your question"
uv run radar search-eval             # scores recall@5 against evals/search_questions.yaml

# Grounded chat (M3) — needs ANTHROPIC_API_KEY in api/.env
uv run radar chat 1 "your question"  # answers only from the document, with citations
uv run radar chat-eval               # citation accuracy, decline rate, cost/question

# 3. Frontend
cd ../web
npm install
npm run dev                          # http://localhost:3000
```

Copy `.env.example` to `.env` for configuration. Secrets stay out of the repo.

## The plan

Built in milestones, each with a checkpoint and something to post:

- **M0** — repo and skeleton ✓
- **M1** — one PDF in (documents/pages tables, upload, PyMuPDF extraction) ✓
- **M2** — search that finds the right page (chunking, embeddings, vector search) ✓
- **M3** — chat with citations (grounded answers, SSE streaming, traces, evals) ✓
- **M4** — the reader (public v0.1): library + PDF/chat reader ✓
- **M5** — automatic ingestion (curated sources, poll, dedup, review inbox) · *(current)*
- **M6** — reading features (reader-specific summaries, compare, quiz, digest, Obsidian export)
- **M7** — deploy and harden (public v1.0): Cloud Run, Vercel, hosted Postgres, cost/quality page

The reusable parts (model clients + routing, tracing, eval runner, structured
extraction) later become the `fde-kit` package.

## License

MIT — see [LICENSE](LICENSE).
