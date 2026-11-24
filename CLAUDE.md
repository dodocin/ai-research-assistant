# CLAUDE.md — working agreement for this repo

This file is the guardrail set for any AI assistant (and human) working in
**AI Research Radar**. Read it before making changes.

## The three rules

1. **A benchmark per task.** Before starting a milestone or feature, state the
   checkpoint that proves it works (e.g. "the right page is in the top 5 for
   ≥16 of 20 questions"). Done means the benchmark is met, not "the code runs."
2. **Nothing is committed before Doruk confirms.** Build, show the diff and the
   passing checks, then wait for the go-ahead. Never `git commit` or `git push`
   unprompted.
3. **Tests are required for new code.** New behaviour ships with a test that
   would fail without it. CI (lint, type-check, tests) must be green.

## Project shape

- `api/` — Python backend (FastAPI). The brain: ingestion, extraction, indexing,
  retrieval, grounded chat, tracing, evals. Managed with **uv**.
- `web/` — Next.js (App Router, TypeScript, Tailwind, shadcn/ui). The reader.
- `docker-compose.yml` — Postgres 16 + pgvector for local dev.
- One Postgres database holds documents, pages, chunks, vectors and traces.
  Schema changes are **Alembic migrations** — never edit the DB by hand.

## Conventions

- **Python**: 3.12, typed throughout. `ruff` for lint + format, `mypy --strict`
  for types, `pytest` for tests. Run from `api/` with `uv run <tool>`.
- **TypeScript**: strict. `npm run lint` and `npm run build` must pass from `web/`.
- **Secrets never touch the repo.** Use a git-ignored `.env` locally (see
  `.env.example`) and Secret Manager in production. No API keys in code, ever.
- **Grounding over recall.** Chat answers come only from retrieved passages and
  cite the page; if the answer isn't in the passages, the model says so.
- **Model routing.** Claude for grounded answers; Gemini Flash for cheap tagging
  and summaries; embeddings behind an `Embedder` interface so models can swap.
- **Trace every model call** (model, tokens, cost, latency) once the LLM layer
  exists (M3).

## Before you commit (local checklist)

```bash
# api/
uv run ruff check . && uv run ruff format --check . && uv run mypy radar && uv run pytest
# web/
npm run lint && npm run build
```

## Milestones

The build runs M0 → M7 (see the build plan). Each milestone has a checkpoint
that must be hit before moving on. Current: **M0 — repo and skeleton.**
