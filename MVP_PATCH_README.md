# AgentForge MVP integration patch

This patch connects the first public user journey:

- registration, login, refresh and logout using the existing backend auth API;
- authenticated routes and session restoration in the React frontend;
- real objective submission to `POST /runtime/execute`;
- live runtime/provider health display;
- explicit per-user opt-in/out for the dedicated Tavily web-search permission;
- mock-heavy sections replaced by a clear coming-soon state;
- Render deployment blueprint and deployment checklist;
- Render PostgreSQL URL normalization for the installed Psycopg 3 driver.

## Apply

Extract this ZIP into the root of your existing `AgentForge-main` project and allow files to be replaced, preserving the included folder structure. Do not extract it over your project parent directory.

## Local validation

Backend (from `backend/`):

```bash
python -m compileall -q .
pytest -q
```

Frontend (from `frontend/`):

```bash
npm ci
npm run build
npm run lint
```

Set `VITE_API_BASE_URL` in `frontend/.env.local` to the local FastAPI URL. The backend `.env` remains local and must never be included in Git.

## Notes

- The backend permission endpoint only lets a signed-in user grant/revoke their own `internet_access` permission. It cannot grant admin, filesystem or code-execution permissions.
- Arbitrary code execution remains disabled.
- Document uploads, persistent task history and background jobs are not included in this MVP patch.
- The frontend stores access/refresh tokens in `sessionStorage`; use a hardened CSP and avoid unsafe HTML rendering. An HttpOnly-cookie auth design is a future security improvement.
- Render's database and web-service plan availability/cost should be reviewed in the Render dashboard before creating resources.
- Do not push to GitHub or deploy until you review the final repository contents and explicitly approve it.
