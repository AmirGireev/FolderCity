# Deploying FolderCity

The frontend runs on Vercel, the backend as a Docker image on Render, and the database on Neon. All three have a free plan. Do the steps in this order.

## 1. Database (Neon)

1. Create a project on neon.tech and a database.
2. In the SQL editor run `CREATE EXTENSION IF NOT EXISTS vector;` (the backend also tries it on start).
3. Copy the connection string (it ends with `sslmode=require`). This is your `DATABASE_URL`.

## 2. Backend (Render)

1. Push the repo to GitHub.
2. On render.com choose **New, Blueprint** and select the repo. It reads `render.yaml`.
3. Fill in the three secret values in the dashboard:
   - `DATABASE_URL`: the Neon connection string.
   - `LLM_API_KEY`: your Gemini key.
   - `FRONTEND_ORIGINS`: the address of your Vercel site, for example `https://foldercity.vercel.app` (no slash at the end). Only this site may call the backend.
4. Open `https://<your-service>.onrender.com/health`. It must answer `{"status":"ok"}`.

Notes
- The free plan goes to sleep after a quiet period and needs up to a minute to wake up. The start page pings `/health` at once and shows "Waking the server…".
- Optional: add a free UptimeRobot monitor that calls `/health` every 5 minutes so the server stays awake. If another project already runs on Render, both share the free monthly hours.
- The embedding model is about 130 MB and needs memory. If the free instance runs out of memory, the assistant falls back to keyword search; check the Render logs.

## 3. Demo embeddings (once)

The demo cities load without the backend, but the assistant needs their search index in the database. Run this once on your computer with the Neon string:

```powershell
cd backend
$env:DATABASE_URL = "postgresql://...sslmode=require"
py scripts/index_demos.py
```

It prints one line per demo (`stored` or `already stored`).

## 4. Frontend (Vercel)

1. On vercel.com choose **Add New, Project** and import the repo.
2. Set **Root Directory** to `frontend`.
3. Add the environment variable `NEXT_PUBLIC_API_URL` with the address of your Render service (for example `https://foldercity-api.onrender.com`, no slash at the end).
4. Deploy. Open the site in a fresh browser window: a demo must open and the chat must answer.
5. Copy the Vercel address into `FRONTEND_ORIGINS` on Render if you have not done so yet, and redeploy the backend.

## Safety checklist

- CORS: only your frontend address (`FRONTEND_ORIGINS`).
- Rate limits per visitor: chat (`RATE_LIMIT_PER_MINUTE`, `RATE_LIMIT_PER_DAY`), GitHub import (`IMPORT_LIMIT_PER_HOUR`), city (`CITY_LIMIT_PER_HOUR`).
- Size and time limits: at most 600 files, 150 MB and 60 seconds per GitHub import.
- Only public `https://github.com/owner/repo` addresses are accepted.
- Secrets exist only as environment variables. `.env` is in `.gitignore`; never commit it. Use `.env.example` as the template.
