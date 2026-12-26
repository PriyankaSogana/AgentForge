# AgentForge MVP deployment

## Target architecture

- Frontend: Vercel, project root `frontend`, framework preset Vite, build `npm run build`, output `dist`.
- Backend: Render Web Service from the repository root using `render.yaml`.
- Database: Neon PostgreSQL (direct connection string), migrations run before the API starts.

## GitHub hygiene

Do not commit `.env`, `backend/.env`, API keys, JWT secrets, `.venv`, `node_modules`, build output, SQLite databases, logs, or workspace uploads. Rotate any credential that was ever committed or shared. Review `git status` and `git ls-files` before the first push.

## Render configuration

The included `render.yaml` creates the API. Set `DATABASE_URL` to your Neon connection string. Set these secret/environment values in the Render dashboard:

- `GEMINI_API_KEY`: required.
- `TAVILY_API_KEY`: optional; required for web research.
- `CORS_ORIGINS`: exact deployed Vercel origin, for example `https://your-project.vercel.app` (no trailing slash).
- `WORKSPACE_ROOT`: the configured path must be backed by a persistent Render disk before enabling user file uploads.

The service starts with `alembic upgrade head` followed by Uvicorn. Keep one API instance during initial deployment so migrations are not run concurrently. Do not enable container/code execution.

## Vercel configuration

- Root directory: `frontend`
- Build command: `npm run build`
- Output directory: `dist`
- Environment variable: `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`

The included `frontend/vercel.json` rewrites SPA routes to `index.html`. After the first Vercel deployment, copy its production origin into Render's `CORS_ORIGINS`, then redeploy the backend.

## MVP smoke test

1. Open the Vercel URL and register a new account.
2. Sign out and sign back in.
3. Run a simple calculator objective.
4. Enable Web Research in Mission Control and run a research objective (requires Tavily key).
5. Disable Web Research and confirm the calculator still works.
6. Verify invalid credentials are rejected and unauthenticated users are redirected to login.
7. Check Render logs and `GET /ready`; do not expose API keys in logs or screenshots.

## Important limitations

This first release executes a task within a single API request and does not yet provide durable background jobs, persistent task history, file uploads, or hostile-code sandboxing. Render's ephemeral filesystem must not be used for durable user files. Configure a persistent disk or object storage before adding uploads.
