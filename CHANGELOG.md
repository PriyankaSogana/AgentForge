# Changelog

## Phase 0: stabilization (no features added; defects from the audit fixed)

### Fixed
- Test-suite: 2 modules failed to collect (`RuntimeTask` not exported); a hidden
  failure in `WorkflowRunner` (error path crashed when no context). 21 -> 106 passing tests.
- Mission Control was permanently `not_initialized`: `api/mission_control/__init__.py`
  shadowed the router module. Endpoints now work and report unwired services as
  `not_configured`; fake metrics (`running_tasks`, `active_agents`) removed;
  `RuntimeEngine.summary` no longer raises.
- Provider health was hardcoded healthy. Gemini now probes the key and model id
  (cached, timeout-bounded, key redacted). Missing key => unhealthy, `/ready` 503.
- Mock provider can only be constructed when `ENVIRONMENT=testing`.
- `/runtime/execute`: unique task ids, input validation, honest `success`/`status`/`error`
  (previously `success: true` wrapping a failure), gated in production.
- Reflection no longer defaults to success on missing provider / unparseable output.
- `ToolExecutor` returned a dict on invalid input (crashed callers); now a `ToolResult`.
  No more "executed successfully" logs for failed tools.
- Concurrent requests corrupted shared engine state; each run now has its own engine.
- Calculator: unary operators, bounded exponent/size, no string operands.
- `PersistenceManager.clear()` crash; test runs no longer write `agentforge.db` into the repo.

### Security
- Removed unauthenticated debug endpoints (`/gemini-test` spent quota, demo memory routes).
- Disabled unsafe/placeholder tools by default (arbitrary file read/write, SSRF, fake search).
- CORS from environment, `*` rejected; fail-fast production configuration validation.
- Removed file-content `print()` from the file writer.

### Tooling
- Pinned dependencies, `requirements-dev.txt`, `pytest.ini`, test isolation (`conftest.py`).
- GitHub Actions CI (backend tests; frontend type-check, lint, build).
- `.gitignore` covers `.env.*`, databases, `node_modules`, `dist`, workspaces, uploads.
- Frontend: unused `axios` removed, lint scoped to `src`, `.env.example`, stale CORS docs corrected.

### Known remaining issues (scheduled for later phases)
Auth, PostgreSQL, real tools, agent architecture (`core/agents` is dead code with import
errors), LLM planner, memory scoping (session memory keys are global), event bus wiring,
queue/scheduler, frontend mock data, single 1.37 MB bundle, deprecated Gemini SDK.
