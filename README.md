# AgentForge AI

Autonomous AI workforce platform: a React/Vite frontend (deploy to Vercel) and a
FastAPI backend (deploy to any Python host).

> **Status: Phase 0 (stabilization) complete. The platform is not yet an
> autonomous workforce.** Read "What works today" before deploying anything.

## What works today (verified by the test-suite and manual runs)

- Frontend: all pages render, type-check, lint clean and build. **Seven of eight
  pages still show static demo data** (each is labelled "Demo Data"). Only the
  Mission Control health pill and the Settings provider card use live endpoints.
- Backend: boots without a provider key and honestly reports it as unhealthy
  (`GET /ready` returns 503). No silent mock fallback exists outside tests.
- `POST /runtime/execute` runs a goal through: keyword planner -> LLM tool
  selection -> tool -> LLM self-check. Each request gets its own engine
  (concurrency-safe). The result status is `completed` only if the
  self-check explicitly succeeds; failures are returned as failures.
- Registered tool: `calculator` only (hardened; no unbounded exponent/string DoS).

## What does NOT exist yet

Authentication and user isolation, PostgreSQL (interim storage is a local SQLite
file), real web search, sandboxed file tools, document/CSV/Excel processing,
repository tools, LLM-driven planning, real specialist agents, background
execution, approvals, streaming, and persistent task history. See the roadmap.

## Safety defaults

| Setting | Default | Meaning |
|---|---|---|
| `ENABLE_UNSAFE_TOOLS` | `false` | `file_reader`, `file_writer`, `http_client`, `web_search` are disabled: they can read/write any path, reach internal networks (SSRF), or are placeholders. Never enable outside local development. |
| `ALLOW_UNAUTHENTICATED_EXECUTE` | auto | `/runtime/execute` is on only in `development`/`testing`; it returns 403 in production until Phase 1 adds authentication. |
| `ENVIRONMENT=production` | | The app refuses to start with a default `JWT_SECRET`, `DEBUG=true`, `ENABLE_UNSAFE_TOOLS=true`, a missing `GEMINI_API_KEY`, or `CORS_ORIGINS=*`. |

## Local development

Backend (Python 3.12):

    cd backend
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements-dev.txt
    cp .env.example .env          # add GEMINI_API_KEY
    python -m pytest -q
    uvicorn app.main:app --reload --port 8000

Frontend (Node 22):

    cd frontend
    cp .env.example .env          # VITE_API_BASE_URL=http://localhost:8000
    npm ci && npm run dev

Checks: `npx tsc -b`, `npm run lint`, `npm run build`. CI (`.github/workflows/ci.yml`)
runs the same backend and frontend checks.

## Configuration notes

- `CORS_ORIGINS`: comma-separated exact origins (your Vercel URL). Optional
  `CORS_ORIGIN_REGEX` for preview deployments.
- `GEMINI_MODEL`: the default id is **unverified**. `GET /ready` probes the key
  and model id against Google; confirm it reports healthy before relying on it.
- `google-generativeai` is deprecated; migration to `google-genai` is Phase 2.
- Backend modules are imported as top-level packages: run from `backend/`.

## Roadmap

0. Stabilize and de-risk (**done**)
1. PostgreSQL, migrations, authentication, per-user isolation
2. Provider layer (new SDK, structured output / function calling, retries, usage)
3. Real, sandboxed tools (search, files, documents, CSV/Excel, repository)
4. Orchestration: LLM planner, specialist agents, verification, approvals, background jobs
5. Memory and knowledge with retrieval
6. API and frontend integration (goal composer, run trace, approvals, history)
7. Observability and deployment hardening
