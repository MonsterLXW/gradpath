# Cosmo Hacks 2026 — Research Digest (brief.md)

Phase 1 research, compiled 2026-12-21. Full sourced evidence: `research/fact-sheet.md`. Machine-readable brief: `research/brief.json`.

## What the competition is

Cosmo Hacks 2026 is a **free, fully-online, international student hackathon** themed **"Tech for Student & Community Life."** Teams of 1-4 build an app, game, website, tool, or experiment that solves one clear problem for students, schools, or local communities. Two divisions are judged separately: **Middle & High School (ages 13-18)** and **College+ (undergrad/master's/PhD)**. Scale as of fetch: 3800+ registrations, 120 countries, 84 judges, 36 sponsors, 7 workshops.

**Hard dates (all CST, UTC-6):**
- Build opens: **Dec 19, 2026, 10:00 AM** (Opening Ceremony) — we are 2 days in
- Build closes / submissions + workshop forms due: **Jan 18, 2027, 4:00 PM** (versions lock at deadline)
- Judging: Jan 18-22, 2027 (remote)
- Winners announced: **Jan 23, 2027, 10:00 AM** (closing ceremony)

That is a **30-day build window**; realistically ~4 weeks of team time after kickoff chaos settles.

## What judges reward (the rubric is the strategy)

Five criteria, **20 points each, base 100** — same rubric in both divisions:

| Criterion | 20 pts asks for |
|---|---|
| Creativity | "Is the idea original, or does it improve an existing solution in a thoughtful way?" |
| Functionality | "Do the main features work? Does the demo show a usable project?" |
| Technical implementation | "Is the project built well? Can the team explain its code, tools, and technical decisions?" |
| Impact and theme fit | "Does it address a clear problem for students, schools, or communities? Would the intended users benefit?" |
| Presentation | "Does the submission clearly explain the problem, solution, how it was built, and demonstrate it working?" |

Score guide: 0 = missing; 1-5 limited; 6-10 partial; 11-15 meets well; 16-20 exceptional with clear evidence.

**Bonus + tie-break mechanics that change strategy:**
- **Workshop bonus: +3 pts per team per workshop** (7 confirmed = up to +21 on top of 100) via attendance form; live attendance qualifies, timezone conflicts allow recording + short takeaway. Forms due Jan 18 4:00 PM. This is cheap free points — attend/record all 7.
- **Ties break on: Impact & theme fit, then Functionality, then Technical implementation.** Theme fit is the single most load-bearing criterion.
- **AI use does not automatically lower your score** — but you must disclose it and be ready to explain your work (judges may ask about code/design/process).
- **GradBuddy track:** $300 (Best Overall $200 + Best High School $100) for the best project helping students make informed decisions about paying for education. Using the GradBuddy API "is considered as part of the judging criteria but is not mandatory."

## Hard constraints (compliance checklist)

1. Built during the official period — prebuilt finished projects are NOT allowed; substantially identical prior hackathon projects are prize-ineligible. If building on prior work, disclose what pre-existed.
2. **Public GitHub repo** with the code — commit history is reviewed for prize eligibility (so: commit steadily, don't dump at the end).
3. **2-3 minute demo video**; judges must be able to open it; **state your division at the start of the video** or you are prize-ineligible.
4. Devpost submission incl. **AI-use explanation**.
5. Teams: 1-4, same division, one team/one submission per person.
6. Third-party content requires permission; no illegal/hateful/harassing/harmful content.
7. Permitted tech is broad: any form factor; open-source libraries/APIs/design assets; FAQ explicitly allows Python + PyTorch/NiceGUI-style stacks.

## Top opportunities spotted (from fact-sheet evidence)

1. **Basic-needs-aware campus life tool.** Hope Center (Temple): **3 in 5 college students lack enough food or stable housing**; federal basic-needs grants ~$100M (Oct 2026). Existing products (YNAB, Too Good To Go, Handshake) each own one slice and none is student/basic-needs-native. An integrated food+housing+transport discovery/support layer with stigma-free UX hits Impact & theme fit hard.
2. **Commute-aware student scheduling.** MTU Cork survey: **85-86% of students miss lectures due to commuting** (Nov 2026 news); Guardian/Irish Independent cover commuter cost + 5-hour daily trips. Citymapper serves city transit, not campus micro-logistics (shuttles, parking, schedule-aware ride splits, safe night routes). Underserved and demo-able with GTFS + campus data.
3. **Money-stress relief tied to education decisions.** Forbes (May 2026): **99% of students report financial stress, 58% link it to mental health**. The GradBuddy track ($300 + API considered in judging) plus College Scorecard data (free, verified) makes a "paying for college / student budget" project a sanctioned, well-tooled path.
4. **Privacy-first campus safety.** Campus safety factors into enrollment decisions (Facilities Dive, Dec 2026); 61% of Wellesley students oppose camera installation — privacy-respecting design (walk-home timing, anonymous tips, safe-route mapping) differentiates against B2B players like Noonlight. Validated by winners: Hawkwatch (TreeHacks 2025 grand prize, surveillance-alert CV) and Shepherd (TreeHacks 2026 grand prize, smart cane).
5. **AI-native study/social re-engagement.** Inside Higher Ed (Nov 2026): "As AI Changes How Students Approach College, Old Challenges Persist"; The Atlantic (Aug 2026): "Even College Students Have Stopped Hanging Out." A tool that uses disclosed AI to reconnect students (club discovery, micro-volunteering, low-key hangouts, peer support — Lean On Me pattern from HackMIT) fits the theme's "community life" half. OmNom (TreeHacks 2025 Most Creative — robot delivering late-night food to students) shows judges reward student-life convenience with a memorable physical/AI hook.

**Win-patterns from verified 2024-2026 winners** (full case studies in fact-sheet §2): FaceTimeOS (Cal Hacks 12.0 grand prize, 1/695), Baddy Buddy (SBHacks 2025 1st entertainment), Shepherd — motorized smart cane with computer-vision obstacle detection (TreeHacks 2026 grand prize, $500k+ event), HackOverflow — Q&A forum for AI agents, won "One Agent Workflow" sponsor prize (TreeHacks 2026), Hawkwatch / BlinkAI / OmNom (TreeHacks 2025: surveillance-alert CV, blink-Morse accessibility, late-night food-delivery robot), Lean On Me / Project Naptha / Controlio (HackMIT notables). Recurring DNA: one-sentence memorable demo ("call your Mac on FaceTime"), real daily friction as the origin story (late-night hunger, missed surveillance moments, visual impairment), reuse of bundled/open models, pre-defined interfaces for parallel team builds, cached heavy inference for demo reliability, narrated tradeoffs. Notably, TreeHacks judges on creativity + technological complexity + social impact — nearly the same rubric as Cosmo Hacks.

## Build assets already in hand

- **Local vLLM + open-weight Qwen** (team infra): current family (verified Dec 2026 on HF) spans text (Qwen4/Qwen3.8-Flash-Next), multimodal image-text (vision demos), Qwen-Image-2.1 (image gen), Qwen3-TTS (voice), Qwen3Guard (moderation), 128K context on the 35B. Zero-cost, offline-safe live inference.
- **Free-tier APIs verified**: Open-Meteo (weather, no key), Overpass/OSM (maps), GDELT (news), College Scorecard (college data), Wikipedia API, Gemini free tier (caveat: data used for product improvement), Groq Dev tier (fast STT/TTS/OCR/structured outputs; quotas account-gated).
- **Sponsor perk stack (claim early, limited quantities)**: n8n Cloud Pro (redeem by Jan 24 2027), Firecrawl 10k credits, Deployxa hosting +90 days, Formaloo $500 top-3 credits, Adaption Labs 500 credits, Mobbin/DevSwarm Pro, .xyz domain (first 350), Tin $300 credits (first 100, 18+), GradBuddy Plan API (free for nonprofits/schools).

## Risks / red flags

- **Timeline**: 30 days total, holidays in the middle (Dec 19 kickoff through Jan 18 close spans New Year). Front-load scope; the verified winners all scoped to a proof-of-concept.
- **Demo reliability**: heavy inference/realtime voice/network deps failed real hackathon teams (no WiFi; slow MacBook inference). Plan cached fallbacks for every live-AI moment.
- **Free-tier throttling**: Gemini/Groq free tiers can rate-limit during demo; keep local vLLM as primary path.
- **AI disclosure compliance**: rules require understanding + explanation; judges may probe code/design. Avoid opaque no-code-only builds without a clear architecture story.
- **Prize-ineligibility traps**: forgetting to state division in the video, non-public repo, or a recycled prior project each void prize eligibility.
- **Sponsor perk scarcity**: "first 100 claimants" (Tin), "up to 350" (.xyz), "up to 500" (n8n/Mobbin) — claim in week 1.
- **Research gaps (honest)**: Devpost rules page was Cloudflare-blocked (canonical rules fetched from cosmohacks.com/rules.html instead); Google News headline items (2026 winner announcements, some survey stats) verified at headline level only — article bodies not fetched; Reddit user-complaint quotes unavailable (blocked). All flagged UNVERIFIED in fact-sheet §7.

## Next-phase recommendation

Ideation should map each candidate idea explicitly to: (a) the 5 rubric criteria, (b) one clear student/community problem with a cited stat, (c) a one-sentence demo hook, (d) the local-Qwen + free-API build path, and (e) the 7-workshop attendance plan for bonus points. The tie-break order means **Impact and theme fit must be the strongest of the five** — pick the problem first, then the tech.