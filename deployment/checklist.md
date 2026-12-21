# GradPath — Pre-Submission Deployment Checklist

Mapped to the official competition requirements (state.json constraints + research/brief + plan/roadmap.md).
**Hard lock: Jan 18, 2027, 4:00 PM CST** — registration, projects, and workshop forms due; final submission versions locked for judging.
Everything agent-prepared below is done or drafted; the NEEDS-HUMAN items are the operator's decisions/actions. **Nothing in this phase was published.**

---

## 1. Public GitHub repo — NEEDS-HUMAN

- [ ] **Operator:** create the public repo + push. (`gh` CLI is available on this machine, but publishing is the operator's decision — no repo was created by this phase.)
- [ ] **Operator:** confirm `.env`, `data/*.db*`, `node_modules/`, `dist/` are gitignored before the first push — already verified by qa/security.md §2 (`git check-ignore -v`: `.env` → backend .gitignore:6, `data/gradpath.db` → :12; full history scanned, 0 secret hits).
- [x] Commit history already tells the build story: all 17 tasks committed task-by-task (state.json phase 7), steady commits across the window = idea.md claim (e).
- [x] Repo-ready README run steps exist: `app/backend/scripts/run_demo.md` + `deployment/README.md`.
- [ ] **Operator (optional, Week 4 per roadmap):** render `plan/architecture.mmd` into the repo/Devpost write-up as the architecture diagram.

## 2. Demo video (2-3 min) — NEEDS-HUMAN (recording), script prepared

- [x] Beat-by-beat script + timings: `app/backend/scripts/run_demo.md` §b (division statement, live intake, majors bars, financed plan card, compare, share link, how-it-was-built close).
- [ ] **Compliance trap (T6): the division statement "College+" MUST be in the FIRST seconds** of the video — the script's beat 1 (0:00-0:20) says it as the opening line. Do not let the edit drop it.
- [ ] **Operator:** record at http://localhost:8302 with the backend up; keep total 2-3 min; **judges must be able to open the video** (brief.json §rules) — upload where the link is public/unlisted, not a local file.
- [ ] **Operator:** filming note from the runbook — use the **$10k/year** form-path budget to show the full financed story on camera ($13,160 loan line, 0.90x payback); the $20k chat sentence makes the loan line $0.
- [ ] **Operator:** rehearse the LLM-down path once before filming (runbook §c: `VLLM_BASE_URL=http://127.0.0.1:9/v1`) so the firewall proof is narratable live.

## 3. Devpost submission — NEEDS-HUMAN (account + submit), content prepared

- [ ] **Operator:** Devpost account + final submission (project + video + repo link + write-up) by **Jan 18, 4:00 PM CST**. No changes after the lock.
- [x] **AI-use disclosure paragraph — drafted** (idea.md §8 / runbook §e): local self-hosted vLLM **Qwen4-35B-A3B-Abliterated** at `fih.luranix.win/v1` (no paid AI APIs); structured-output contract (`response_format: json_object` + strict schema validators); deterministic fallback (keyword intake + template narrative; plan numbers never LLM-sourced). **No third-party data egress** — LLM calls send only the interest sentence to the self-hosted endpoint (verified qa/security.md §2 data/privacy).
- [x] Tradeoffs paragraph material (runbook §e): cached Scorecard extracts, cached GradBuddy plan for demo reliability, LLM-firewall doctrine.
- [x] Evidence screenshots: `qa/screenshots/` (15 files, all demo beats at 375/768/1280) — capture fresh ones during recording per runbook §e if preferred.
- [ ] **Operator:** problem stats cited in the write-up/video: 99% financial stress / 58% link to mental health (Forbes, May 19 2026); three in five lack enough to eat or stable housing (Hope Center, Temple) — via idea.md §1.

## 4. Workshop attendance forms (bonus points) — NEEDS-HUMAN

- [ ] **GradBuddy workshop** "Packing Your Knapsack for College: Big Life Decisions as Optimization Problems" — ran **Dec 20, 12:30 PM CST**. If not attended live: submit the recording-takeaway/attendance form by Jan 18 4pm CST (roadmap Week 1).
- [ ] **Jan 18 workshop** (10:30 AM CST, mechanical design — if eligible): attend + file the form same morning (roadmap submission-day plan).
- [ ] File **any** remaining eligible workshop forms + recording takeaways before the lock — bonus points ride on these.
- [x] GradPath's optimization framing is verbatim-tied to the workshop title (roadmap risk 4) — mention it in the write-up for coherence.

## 5. Supporting NEEDS-HUMAN items (from architecture §13 / state.json)

- [ ] **Scorecard API key** — register free at collegescorecard.ed.gov. Optional: cache-first works without it; only needed for live refresh (roadmap: never on the critical path).
- [ ] **GradBuddy API access** — register at uat.gradbuddy.io/developers (the Dec 20 workshop is the sanctioned contact point). Optional: cached sample plan proven by the e2e suite.
- [ ] **VLLM_API_KEY placement** — the key lives in `~/ThatGuyBot/.env` (`sk-basalt-…`). Operator decides: reuse it in `app/backend/.env` (gitignored) or issue a demo-specific key. **Never commit it**; required on EVERY route incl. `/v1/models`.
- [ ] **n8n Cloud Pro perk** (by Jan 24, 2027) — stretch; do not block submission on it (roadmap Week 4).

---

## Agent-prepared (done, in this package)

- [x] Production build verified by running it (`npm run build` green; `dist/` with hashed assets + favicon + fonts).
- [x] Env matrix complete (every variable the code reads, defaults + demo necessity) — `README.md` §b; deployment template `deployment/.env.example`.
- [x] Three deployment options scoped with NEEDS-HUMAN boundaries — `README.md` §c.
- [x] Demo-day readiness checklist — `README.md` §d (all green as of deploy-prep except the on-demo-day items).
- [x] Optional local-only container stack — `docker-compose.yml` + `Dockerfile.backend` + `Dockerfile.frontend` + `nginx.conf` (prepared, never published; demo runs fine without Docker).
- [x] Hosting commands + CORS tightening — `deploy-notes.md`.