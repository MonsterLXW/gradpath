# GradPath — Deployment Notes (exact commands)

Companion to `README.md`. The bare-metal operator runbook is `app/backend/scripts/run_demo.md`;
these notes cover the hosting variants (static frontend host + separate API host).

---

## 1. Host the frontend (`app/frontend/dist/`) on any static host

`dist/` is a fully static Vite production build (hashed assets, bundled woff2 fonts, `favicon.svg`).

1. Build:
   ```
   cd app/frontend
   npm ci
   npm run build        # outputs dist/
   ```
2. Upload/publish `dist/` (the folder contents, not the wrapper):
   - GitHub Pages: push `dist/` to the `gh-pages` branch (or Actions deploy). The app is **hash-routed** (`#/intake`, `#/plan`, …), so no rewrite rules are strictly required.
   - Cloudflare Pages / Netlify / Vercel: framework preset "Vite", build command `npm run build`, output directory `dist`.
3. SPA fallback (recommended even with hash routing, for non-hash deep links): rewrite **all** unknown paths to `/index.html` with status 200.
   - Netlify `_redirects`: `/*  /index.html  200`
   - Vercel `vercel.json`: `{"rewrites":[{"source":"/(.*)","destination":"/index.html"}]}`
   - nginx: `try_files $uri $uri/ /index.html;` (already in `deployment/nginx.conf`)
4. Point the built app at the API: the SPA calls same-origin `/api` + `/health`. On a static host with a separate API origin, either (a) put the API behind the same domain via the host's proxy/rewrite, or (b) serve through a proxy as in `nginx.conf`. There is no runtime API-URL env in the frontend — same-origin proxying is the design (vite.config.ts).

## 2. Run the backend on an API host

```
cd app/backend
python -m pip install -r requirements.txt
python -I seed.py                                   # once, if the data volume is empty (idempotent)
python -m uvicorn main:app --host 0.0.0.0 --port 8301
```

- No `--reload` in production.
- `HOST`/`PORT` env vars are honored by `python main.py` (defaults 127.0.0.1:8301); uvicorn CLI flags win when passed.
- Data: SQLite at `data/gradpath.db` (override with `GRADPATH_DB_PATH` as a **process env var** — `db.py` resolves it before the in-app `.env` loader runs). Mount/persist that directory on any host with an ephemeral filesystem.

## 3. Env vars the app reads (hosted deployment)

| Var | Hosted-deployment guidance |
|---|---|
| `VLLM_BASE_URL` / `VLLM_MODEL` / `VLLM_API_KEY` | Point at the self-hosted vLLM endpoint. **It must be network-reachable from wherever the backend runs** — the default `https://fih.luranix.win/v1` is a Cloudflare tunnel to a private (Tailscale) box; a hosted backend elsewhere cannot reach it unless the tunnel stays public. If unreachable, the app degrades to the proven fallback path (full loop, template narrative) — set the vars anyway so the AI moment returns when the tunnel is up. The key rides on EVERY route incl. `/v1/models`; store it in the host's secret store, never in the repo. |
| `SCORECARD_API_KEY` | Optional — cache-first works without it (seeded extracts serve the demo with zero live HTTP). |
| `GRADBUDDY_API_KEY` | Optional — cached sample plan proven; co-branded link still renders. |
| `FRONTEND_ORIGIN` | **CORS tightening for a real host:** set to the exact public frontend origin (e.g. `https://gradpath.example.com`). The committed default names `http://localhost:8302` only (SEC-1 fix — no wildcard). If the API is same-origin-proxied through the static host, CORS is not exercised, but set it anyway for direct API access. |
| `HOST` / `PORT` | `0.0.0.0` + the host's assigned port inside containers; `127.0.0.1` + 8301 behind a proxy. |

## 4. CORS tightening checklist (real host)

- [ ] `FRONTEND_ORIGIN` = the public origin(s) actually serving the SPA (one named origin per backend instance; the middleware takes a single value — run one backend per origin or extend the list in `main.py` if the operator later adds a second frontend host).
- [ ] No wildcard `*` origin (already the committed posture).
- [ ] Methods/headers stay permissive by template default (§9) — acceptable for a public demo API with no credentials in play; tighten if the operator adds auth later.

## 5. Container path (optional, local-only)

`deployment/docker-compose.yml` + `Dockerfile.backend` + `Dockerfile.frontend` + `nginx.conf` prepare a two-service local stack (backend :8301 with a `data/` volume, frontend nginx :8302 proxying `/api` + `/health` to the backend). Prepared, never published; the demo runs fine without Docker.

```
cd deployment
cp .env.example .env        # fill VLLM_API_KEY (never committed)
docker compose up --build   # backend :8301, frontend :8302
```

First run with an empty host `data/` dir: seed inside the container —
`docker compose exec backend python -I seed.py`.