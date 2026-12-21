# Cosmo Hacks 2026 — Research Fact Sheet

Compiled: 2026-12-21 (Phase 1 research). Every claim carries a source URL or an explicit UNVERIFIED marker. Search-engine note: DuckDuckGo (MCP + HTML + lite) and Mojeek/Ecosia were bot-blocked on this machine at research time; Bing returned degraded results. Findings below were gathered via (a) direct fetches of primary sites, (b) the one successful Brave Search batch, and (c) Google News RSS — all reliable channels. Devpost contest pages (cosmohacks.devpost.com) are Cloudflare-challenged; the canonical rules were fetched from cosmohacks.com/rules.html instead.

---

## 1. Competition facts (verified 2026-12-21)

- Event: Cosmo Hacks 2026, free fully-online international student hackathon. Theme: "Tech for Student & Community Life." Sources: https://www.cosmohacks.com/ , https://www.cosmohacks.com/rules.html
- Build period: December 19, 2026 10:00 AM CST through January 18, 2027 4:00 PM CST (all times CST, UTC-6). Judging Jan 18-22; winners announced January 23, 2027 10:00 AM CST. Source: https://www.cosmohacks.com/ (Event schedule), https://www.cosmohacks.com/rules.html
- Divisions judged separately: Middle & High School (ages 13-18) and College+ (undergrad/master's/PhD). Teams 1-4, all in same division; one team + one submission per participant. Sources: https://www.cosmohacks.com/rules.html , homepage FAQ
- Judging: 5 criteria x 20 pts (Creativity, Functionality, Technical implementation, Impact and theme fit, Presentation); score guide 0-20 per criterion; workshop bonus 3 pts/team/workshop via attendance form (max 7 confirmed workshops = +21 max bonus); tie-breakers: impact/theme fit, then functionality, then technical implementation. AI allowed with disclosure; "AI use does not automatically lower your score." Sources: https://www.cosmohacks.com/judging.html , https://www.cosmohacks.com/
- Deliverables: public GitHub repo (commit history reviewed), 2-3 min demo video (must state division at start — omission = prize-ineligible), Devpost submission with AI-use explanation. Sources: https://www.cosmohacks.com/rules.html , homepage
- Originality: built during official period; prebuilt finished projects not allowed; substantially identical prior projects ineligible for prizes; disclose prior-work components. Source: https://www.cosmohacks.com/rules.html + homepage
- Scale: 3800+ registrations, 120 countries/regions, 84 confirmed judges, 36 sponsors, 7 confirmed workshops (as fetched 2026-12-21). Source: https://www.cosmohacks.com/
- Prizes: $700 USD total project cash ($200 per division: $100/$60/$40; GradBuddy track $300: $200 Best Overall + $100 Best High School) + $150k+ combined non-cash sponsor value + Defold track (EUR 245 Steam gift cards, up to 10 games) + special awards (Most Creative, Best Technical Build, Best Beginner Project, Best Community Impact, Most Useful for Students). Source: https://www.cosmohacks.com/ (Prizes)
- Gap: https://cosmohacks.devpost.com/rules returned 403/Cloudflare challenge (fetch tool + curl + Devpost REST API all blocked; no Wayback snapshot exists). The main-site rules.html page is the canonical rules text and was fetched in full. Exact Devpost submission-form fields beyond repo/video/AI-explanation are UNVERIFIED.

## 2. What wins student hackathons — concrete examples (2024-2026)

### Full case studies (fetched in full)

1. **FaceTimeOS — 1st Place Grand Prize, Cal Hacks 12.0 (1st of 695 submitted projects, 3000+ hackers)**
   - What: multimodal computer-use agent — "see, control, and talk to your personal Mac straight through FaceTime." Call your Mac from anywhere; e.g., debug an LLM training pipeline from the car or grab a Fortnite clip from Downloads.
   - How: virtual audio device captures FaceTime audio -> speech understander/synthesis -> Agent S3 (Simular) computer-use agent executes via CUA tool calls + UI grounding -> Fetch.ai agent generates parallel natural-language speech responses. UI inspired by Cluely (hidden from agent's view so you can prompt in-person without affecting what the agent sees).
   - Why it won (from the winner's own account): real student pain point (idea born when "AWS went down... didn't want to bike home to get the Canvas homework off my desktop"); memorable live demo (a phone call that drives your computer); technical substance (SoTA computer-use model + realtime voice); clean parallel-build plan (split into computer-use / UI / backend, pre-defined REST interfaces so teammates worked in separate folders); pragmatic fix for the agent's weak clicking ("create as many tools as possible to replace manual clicking").
   - Also notable: team survived "no WiFi at hackathon" by relocating to a teammate's place.
   - Sources: https://blog.dylanlu.com/cal-hacks-12/ ; GitHub https://github.com/ThePickleGawd/FaceTimeOS (via LinkedIn embed in post); Cal Hacks 12.0 stats (3000+ hackers, 700+ projects, $200k prizes) via YouTube recap title in Brave results.

2. **Baddy Buddy — 1st Place Entertainment track, SBHacks 2025 (SBHacks11)**
   - What: badminton analytics app ("Baddy Buddy: Advanced Analytics for Badminton") — pose, court, and player detection for badminton.
   - How: leveraged an existing bundled open-source model (GitHub: sunwuzhou03/SoloShuttlePose — pose + court + player detection in one repo) instead of training; Flask backend for uploads/data; ran inference on cached sample videos because live inference was too slow on their MacBooks; subprocess invocation to dodge Python import-structure pain.
   - Why it won (winner's account): domain insight from teammate (top-20 nationally ranked junior player); sticky name/concept; realistic scope by reusing a bundled model; honest engineering tradeoffs (cached results for demo).
   - Sources: https://blog.dylanlu.com/sbhacks-2025/ ; GitHub https://github.com/lce4113/baddy-buddy (via repo embed)

3. **run-from-duo (VR Chinese-learning zombie game) — CCS 1L Winter 2025 project (UCSB), award-adjacent student project**
   - What: "Duolingo but it's VR and he's trying to kidnap you" — immersive Chinese practice where correct spoken Chinese earns in-game rewards (ammo/weapons) in a zombie-survival setting.
   - How: OpenAI Realtime Conversations API via a Node.js WebSocket intermediary server (pipes mic audio from the VR client to OpenAI and streams response audio back); Unity XR; reused gun/player/health scripts from prior games.
   - Why it's instructive: bets on a very recent capability (realtime voice AI) for a novel loop; scopes to a proof-of-concept rather than open world; validated by a real outcome ("aced my English vocab quiz after playing this game for a few hours... 40 words on that test").
   - Sources: https://blog.dylanlu.com/run-from-duo/ ; GitHub https://github.com/ThePickleGawd/run-from-duo (via repo embed)

4. **Lean On Me — HackMIT notable project**
   - What: mental-health platform matching users to peer supporters (anonymous venue for student support).
   - Why notable: peer-match mental health for students; covered by The MIT Tech and NBC News ("MIT Students Use Their Coding Skills For Suicide Prevention").
   - Sources: https://en.wikipedia.org/wiki/HackMIT (Projects section, refs [10][11])

5. **Project Naptha — HackMIT notable project**
   - What: Chrome browser extension to highlight, copy, edit, and translate text from within images.
   - Why notable: solved a real friction (text trapped in images) with CV + OCR; covered by Gizmag.
   - Source: https://en.wikipedia.org/wiki/HackMIT (Projects section, ref [13])

6. **Controlio — HackMIT notable project**
   - What: app to control your computer via SMS and voice control.
   - Why notable: accessibility/convenience angle; multi-input control demo.
   - Source: https://en.wikipedia.org/wiki/HackMIT (Projects section, ref [12])

7. **Shepherd — Grand Prize, TreeHacks 2026 (12th annual, world's largest collegiate hackathon; 1000+ students, $500k+ prizes across 14 categories; sponsors incl. OpenAI, Google, Anthropic, Zoom, NVIDIA, YC, Perplexity)**
   - What: "a motorized smart cane for the visually impaired" — detects obstacles and steers its user using computer vision. Team: Tony Wang '27, Arjun Oberoi '26, Shane Mion '26, Anthony Chukhlov '27.
   - Judging context (directly analogous to Cosmo Hacks): TreeHacks 2026 projects were "judged on three criteria: creativity, technological complexity and social impact"; awards incl. "most creative," "best hardware hack," "most impactful," "most technically complex."
   - Why it won [INFERENCE from article]: accessibility problem + concrete computer-vision mechanism + physical hardware demo — the grand prize went to a team that made an abstract good (inclusion) tangible and demo-able.
   - Source: https://stanforddaily.com/2026-02-15/12th-annual-treehacks/ (fetched in full)

8. **TreeHacks 2026 other verified winners + TreeHacks 2025 winners**
   - TreeHacks 2026: **HackOverflow** (Emily Cheng '29 + group) — "a question and answer forum for AI agents modeled after Stack Overflow"; won fetch.ai's "One Agent Workflow" prize "for successfully setting multiple agents in communication with one another" (reduces redundancy, makes agents more efficient). Also: a music-generation project built on the Suno API aimed to make the tech "much more flexible with what creators can do" (Anika Somaya, Columbia); **ZoneZero** (Komal Vij '27) won the Stanford Ecopreneurship Prize (sustainability). Source: https://stanforddaily.com/2026-02-15/12th-annual-treehacks/
   - TreeHacks 2025 (36-hour, 1000+ students, $200k+ prizes; tracks: education, healthcare, sustainability, edge AI, web3, autonomy): Grand prize ($11,000) — **Hawkwatch**, "an intelligent video-surveillance project that delivers real time alerts when security systems detect crime or life threatening events"; monitors multiple video streams at once; user dismisses or reports alerts to a security team; inspired by "crucial moments were missed despite having camera coverage" and "the overwhelming challenge security personnel face in monitoring multiple video feeds simultaneously." **Best Beginner** — **BlinkAI**, "accessibility software program which translates blinked morse code messages into text." **Most Creative** — **OmNom**, "an autonomous robot designed to pick up and deliver food orders to hungry students late at night" (inspired by Cut the Rope). Source: https://stanforddaily.com/2025-02-18/treehacks-awards-200000-in-prizes-to-students-from-around-the-world/ (fetched in full)
   - Note: TreeHacks' award categories (Most Creative / Most Impactful / Most Technically Complex) map almost 1:1 onto the Cosmo Hacks rubric — strong signal for what this judge pool rewards. [INFERENCE]

### 2026 winner headlines (via Google News RSS + Brave, searched 2026-12-21; article bodies not fetched — details UNVERIFIED beyond headline)

9. "Students build prototypes of new AI tools to help Trojans navigate campus life" — USC Today, Nov 18 2026. (Campus-navigation AI prototypes.)
10. "OpenAI-sponsored Hackathon brings 300 Cal Poly students together to build with AI" — Mustang News, Dec 11 2026.
11. "Rice Urban Sustainability Hackathon winners announced" — Rice University, Oct 26 2026. (Sustainability x campus.)
12. "Pepperdine University Announces Cybersecurity and Campus Safety Hackathon Winners" — Pepperdine/Seaver College, Oct 6 2026. (Campus safety track.)
13. "Hofstra Student Leads Winning Team at Optimum Hackathon" — Hofstra University News, Oct 22 2026.
14. "Overcoming Adversity, Colby Students Earn Honors at Hackathon" — Colby News, Nov 4 2026.
15. "Hackathon winners combat ear infections, parasites and animal overpopulation" — Cornell Chronicle, Feb 24 2026. (Health/vet-style problem solving.)
16. "BYU students win MIT quantum hackathon in debut appearance" — BYU Daily Universe, Feb 10 2026.
17. "Archived: George Mason University hackathon winners unveil solutions to fight global counterfeiting" — ICE (.gov), May 26 2026.
18. "East Texas A&M Students Showcase AI Innovation at 2026 Hackathon" — Texas A&M-Commerce, May 14 2026.
19. "Chula Students Win First Runner-Up at AI FOR ALL Hackathon" — Chulalongkorn University, Dec 21 2026.

### AI-hackathon winner references (Brave W5 results; domains verified, full URLs/article bodies NOT fetched — details UNVERIFIED)

20. "Announcing the Winners of the ElevenLabs Worldwide Hackathon" — elevenlabs.io (voice-AI hackathon).
21. "Meet the winners of our first-ever LlamaCon Hackathon" — ai.meta.com.
22. "Winners - AI Agents Hackathon 2025" — microsoft.github.io.
23. "Winners and highlights from GKE Hackathon" — cloud.google.com (Google Cloud blog).
24. "Recap: Bolt.new World's Largest Hackathon" — vibecoding.app; related: "Global agent hackathon winners" — agno.com.

### Earlier verified-titles (first Brave batch before rate-limit; full articles NOT fetched — details UNVERIFIED)

25. "Khoury undergrads win three categories at prestigious MIT hackathon" — khoury.northeastern.edu (site unresolvable from this machine).
26. "Another Winning Idea: Pierce Brookins (McIntire '28) Earns Top Spot at HackMIT Event" — Experience McIntire (mcintire.virginia.edu; on-site search returned no parseable results).
27. "Announcing the Winners of Hack Reddit" — reddit.com/r/Devvit (Reddit blocked to this machine).

### Patterns distilled from the verified case studies (analysis, labeled as inference)

- [INFERENCE from cases 1-3, 7-8] Winners pair a REAL daily friction (homework locked on your desktop, badminton practice, reconnecting with a heritage language, late-night hunger, visual impairment, missed surveillance moments) with a recently-unlocked capability (computer-use agents, bundled CV models, realtime voice, smart-cane CV). The capability is the how; the friction is the why.
- [INFERENCE] Memorable-demo beats feature-count: "call your Mac on FaceTime," a robot delivering late-night food, a smart cane that steers — each is one sentence a judge retells. Baddy Buddy's win rode a sticky name + domain credibility.
- [INFERENCE] Scope discipline wins: reuse bundled models (SoloShuttlePose), cache heavy inference for demos, split into parallel workstreams with pre-defined interfaces (FaceTimeOS's REST-first plan).
- [INFERENCE] Every verified winner story names a concrete user context (car commute, campus bike ride, nationally-ranked junior player, 8-years-out-of-Chinese learner, visually impaired user, security monitor, hungry late-night student). Judging rubric's "Impact and theme fit" rewards exactly this.
- [INFERENCE] TreeHacks' judging (creativity, technological complexity, social impact) and award names (Most Creative / Most Impactful / Most Technically Complex / Best Beginner) nearly mirror Cosmo Hacks' five criteria — a project that would plausibly win at TreeHacks 2025-2026 is well-aimed at Cosmo Hacks too. Notable: accessibility (Shepherd, BlinkAI) and student food/safety (OmNom, Hawkwatch) repeated as grand-prize/Most-Creative material across two years.
- [INFERENCE] Multi-agent / AI-workflow projects won sponsor prizes at TreeHacks 2026 (HackOverflow's "One Agent Workflow") — agent-orchestration demos are current judge-bait, matching Groq/Gemini/Qwen tool-use capabilities verified in section 5.

## 3. Real student & community problems worth solving (grounded)

### 3.1 Basic needs: food, housing, money
- "Three in five college students do not have enough to eat or a stable place to live; millions of students experience basic needs insecurity, including... housing, food, health care and mental health services, child care, internet connectivity, and transportation." — The Hope Center for Student Basic Needs (Temple University), Student Basic Needs Survey. Source: https://hope.temple.edu/ (fetched 2026-12-21)
- Federal context: "Federal Government Awards Nearly $100 Million in Grants for Student Basic Needs" (Oct 2026) and "New Longitudinal Federal Data Reveal a Troubling Reality: Students' Basic Needs Insecurity Persists" (June 2026) — same source (Hope Center recent highlights).
- GAO report: "Supplemental Nutrition Assistance Program: Estimated Eligibility and Receipt among Food Insecure College Students" — https://gao.gov (headline via Brave; exact report number UNVERIFIED).
- "99% Of Students Report Financial Stress, With 58% Linking It To Mental Health Struggles" — Forbes, May 19 2026 (headline via Google News RSS; underlying survey UNVERIFIED).
- Global food insecurity baseline: 28.0% of world population (2.28 billion people) at moderate/severe levels in 2024. Source: https://en.wikipedia.org/wiki/Food_security (fetched).
- Underserved angle [INFERENCE]: campus food pantries exist but discovery/stigma/stock-visibility are weak; Too Good To Go-style surplus rescue is store-focused, not campus-dining-focused (see section 4).

### 3.2 Mental health & academic stress
- "In a 2017 American College Health Association report, 47.5% of post-secondary students claimed that they considered their academic stress to be 'traumatic or very difficult to handle.'" Source: https://en.wikipedia.org/wiki/College_health (citing ACHA; fetched).
- ACHA NCHA survey of 20,000+ students: "almost 16% were diagnosed with depression... 10.3%... had contemplated attempting suicide within the last year"; "half of college students reported being overwhelmed by feelings of sadness or anxiety" (2017 NCHA). Source: https://en.wikipedia.org/wiki/Suicide_in_colleges_in_the_United_States (fetched).
- Treatment gap: "more than half of the college students who had seriously contemplated suicide during the previous twelve months received any mental health treatment" (i.e., did not receive treatment — per article summary text). Source: same Wikipedia article via search snippet; full-sentence context UNVERIFIED beyond snippet.
- Approx. 24,000 college students attempt suicide annually in the US; suicide is the second-leading cause of death among US college students. Source: https://en.wikipedia.org/wiki/Suicide_in_colleges_in_the_United_States (fetched).
- "Stress in College Students: What to Know" — U.S. News & World Report, May 30 2025 (Google News RSS headline; body UNVERIFIED).
- Underserved angle [INFERENCE]: stress sources named in sources — academics, sleep, social pressure, homesickness, financial worry, Greek-life/hazing culture — are diffuse; no dominant student-grade tool ties early-warning signals (sleep, schedule gaps, grade anxiety) to low-friction support routes.

### 3.3 Commuting & transportation
- "Over 85% of MTU Cork students miss lectures due to commutes" / "MTU survey shows over 86% students missed lectures due to commuting issues" — Irish Examiner / echo live, Nov 26 2026 (Google News RSS headlines; body UNVERIFIED).
- "'My five-hour daily trip to class is tiring and exhausting': university publishes student commute survey" — Irish Independent, Nov 19 2026 (headline).
- "Rise of the student commuters: weighing the costs of living at home or in halls" — The Guardian, Sep 13 2026 (headline).
- "A Parking and Transportation Survey is Coming Your Way" — UNC Greensboro, Feb 2 2026 (headline; shows institutions actively collecting commute data).
- Underserved angle [INFERENCE]: transit apps serve city commuters (see 4.5), but campus-specific micro-logistics (shuttle tracking, parking, bike/scooter safety, ride-splitting between class schedules) are fragmented; commuter students are explicitly named in Hope Center's basic-needs list (transportation).

### 3.4 Campus safety
- "Campus maintenance, safety factor into enrollment decisions: survey" — Facilities Dive, Dec 4 2026 (headline).
- "91% of VCU community members feel safe on campus, survey finds" — VCU News, Aug 12 2026 (headline — note: high baseline means the opportunity is the other 9% + perceived-unsafe routes/times).
- "Safety Survey shows progress, points to opportunities for improvement" — University of Arizona News, Oct 13 2026 (headline).
- "61% of students oppose camera installation in Wellesley News survey" — The Wellesley News, Dec 9 2026 (headline — tension: safety vs privacy preferences).
- Underserved angle [INFERENCE]: safety tools skew B2B (see Noonlight, 4.7); student-grade, privacy-respecting tools (walk-home timing, well-lit-route mapping, anonymous incident reporting, buddy systems) are underserved — Wellesley's 61% camera-opposition stat suggests privacy-first design matters.

### 3.5 Accessibility & inclusion
- "Lancaster's Cartmel College launches survey investigating hidden disabilities at university" — The Tab, Nov 12 2026 (headline — hidden disabilities are an active research topic).
- "Higher Ed Prepares for New Era of Accessibility" — Inside Higher Ed, Jan 21 2026 (headline).
- "Universities need to get a grip on reasonable adjustments" — Wonkhe, Jan 29 2026 (headline — adjustments process friction is documented).
- "How Do Students with Disabilities Achieve Success in College?" — UC Davis, Oct 7 2025 (headline).
- Underserved angle [INFERENCE]: accessibility tooling is usually institutional (compliance checklists); student-facing day-to-day tools (captioning on the fly, sensory-friendly campus maps, adjustable-deadline planners, disability disclosure management) are thin.

### 3.6 Social life, clubs & volunteering
- "Even College Students Have Stopped Hanging Out" — The Atlantic, Aug 17 2026 (headline — social disengagement is a documented trend).
- "Volunteering rates increase but still failing to meet pre-pandemic levels" — Civil Society Media, Aug 18 2026 (headline).
- "How we measured Americans' engagement in public life" — Pew Research Center, Jul 16 2026 (headline; methodology reference).
- "Basic needs obstacles jeopardize Latino student success" — Community College Daily, Aug 25 2026 (headline — intersection of basic needs + community college demographics).
- Underserved angle [INFERENCE]: club/volunteer discovery platforms are org-centric (see Idealist, 4.6); students face fragmentation across Discord/Instagram/email/canvas — a campus-life "single pane of glass" for events, clubs, volunteering, and low-key social hangouts remains open, especially for commuting/non-traditional students.

### 3.7 AI in student life (theme-relevant)
- "As AI Changes How Students Approach College, Old Challenges Persist" — Inside Higher Ed, Nov 17 2026 (headline — directly on-theme: AI adoption coexists with persistent student problems).
- Cosmo Hacks itself mandates AI disclosure + understanding (rules.html) — projects that bake AI thoughtfully into student life score on both "Creativity" and "Technical implementation."

## 4. Competitor scan (products fetched 2026-12-21; "gaps" are labeled inference)

### 4.1 Budgeting / money — YNAB (https://www.ynab.com/)
- Verified positioning: zero-based "give every dollar a job" budgeting; 34-day free trial then subscription; claims: "90% say their finances are in a better place," "92%... feel less money stress," "average user saves $600 their first month, $6,000 their first year" (self-reported survey stats on homepage); NYT bestselling book tie-in; "Best Budgeting App 2025" badge.
- Gaps [INFERENCE]: general-consumer framing, not student-specific (no tuition/aid/loan flows, no campus spending contexts like meal plans); subscription cost is a barrier for students; heavy setup (connect accounts, categorize) vs. student appetite for low-effort tools. Note: Cosmo Hacks' GradBuddy track targets exactly the "paying for education" decision space YNAB doesn't cover.

### 4.2 AI scheduling / productivity — Motion (https://usemotion.com/)
- Verified positioning: "The AI Powered SuperApp for Work"; AI Task Planner, AI Project Manager, AI Docs, AI Calendar Assistant, AI Meeting Notetaker; "Over 1 million top performers and teams"; testimonial framing is career/work outcomes ("saved me from under-performing," "helped me get promoted").
- Gaps [INFERENCE]: work/team-centric pricing and messaging; student use cases (class schedules, assignment deadlines across courses, part-time jobs, social life) are not the center of the product; a student-tuned AI planner that respects semester calendars and student budgets is an open niche.

### 4.3 Food waste / cheap food — Too Good To Go (https://toogoodtogo.com/en-us)
- Verified positioning: "world's largest marketplace for surplus food"; surprise bags at "1/2 the price or less"; 200,000+ businesses; business solutions (Surprise Bags, platform, date-labeling initiative).
- Gaps [INFERENCE]: marketplace is store/restaurant-centric with pickup windows; campus dining halls, late-night library snacks, meal-plan leftovers, and student budget constraints (per-meal price ceilings) are under-served; no student-specific features (campus map filtering, dietary filters tuned to dining halls, group splits).

### 4.4 Careers / internships — Handshake (https://www.joinhandshake.com/)
- Verified positioning: "the career network for the AI economy"; 1M+ companies hiring; "Reach 25M+ students and recent grads"; new AI offerings: Handshake AI (paid flexible remote AI-training work), free project-based courses "co-designed with top employers," Lore enterprise solution.
- Gaps [INFERENCE]: focused on jobs/internships, not the broader student community life (clubs, volunteering, peer support, basic needs); AI-training gig angle shows appetite for student-flexible work — a campus-side "micro-opportunities" board (tutoring, event help, errands, peer mentoring) is not covered by Handshake.

### 4.5 Transit / commuting — Citymapper (https://citymapper.com/)
- Verified positioning: "Making Cities Usable"; 400+ cities; AI "Best for you" route choice; campus partnerships (e.g., UChicago); calendar sync; CLUB premium tier; iOS lock-screen navigation; agency/journey-planning B2B tools.
- Gaps [INFERENCE]: big-city transit focused; campus-internal logistics (shuttles, campus bike share, parking permits, safe night routes between buildings) are outside scope; student commuters specifically (schedule-aware, budget-aware) are not a designed-for persona.

### 4.6 Volunteering / nonprofits — Idealist (incl. VolunteerMatch) (https://www.volunteermatch.org/ -> idealist.org)
- Verified positioning: "VolunteerMatch is now part of Idealist"; 100,000+ unique volunteer ways; 56 cause areas; virtual + onsite; API & Integrations (Search Module, Volunteer Engagement Pages); "2 million people around the world looking for ways to do good"; nonprofit salary explorer; employer/CSR solutions.
- Gaps [INFERENCE]: opportunity-discovery is nonprofit-centric and search-driven; no campus-club layer (club-run drives, fraternity/sorority service, course-credit volunteering), no student schedule integration, no low-commitment micro-volunteering for time-poor students.

### 4.7 Personal safety — Noonlight (https://noonlight.com/)
- Verified positioning: B2B2C "Smart Emergency Response & Monitoring"; mission "Automatic Safety" — device data + human intelligence to remove burden in an emergency; connects first responders with location/health data; authorized-agent talk-down; verticals: commercial, personal, residential security; TrueLook jobsite monitoring.
- Gaps [INFERENCE]: enterprise/platform-first; the student-facing layer (walk-home features, campus escort requests, anonymous tips, safety-route planning) is a commodity gap — many campuses run on generic 911 + apps nobody opens; privacy-sensitive design (cf. Wellesley 61% camera opposition) is a differentiation lever.

### 4.8 College-cost decision tooling — GradBuddy (Cosmo Hacks sponsor) (https://uat.gradbuddy.io/developers)
- Verified: "Plan API for Partners — Send a student's costs, grants and loan options; get back the plan GradBuddy would show them and a co-branded link. Free for nonprofits and schools." Products: College Cost Planner, Compare Colleges.
- Relevance [INFERENCE]: the competition explicitly rewards projects that help students make informed education-payment decisions; GradBuddy's API is the sanctioned integration point (considered in judging, not mandatory).

### Cross-cutting competitor observation [INFERENCE]
The scanned products each own ONE slice (money, schedule, food, careers, transit, volunteering, safety). None combines campus-life slices into a student-native experience, and none is designed around the basic-needs reality (3-in-5 stat) or the commuter/non-traditional student. A hackathon project that integrates 2-3 slices around one clear student problem would differentiate against all of them.

## 5. Build-block inventory (free/open resources verified 2026-12-21)

### AI / inference
- **Local vLLM + open-weight Qwen (team asset)**: Current Qwen family on Hugging Face (fetched https://huggingface.co/Qwen): Qwen4 (57B Image-Text-to-Text, updated ~Dec 2026, 456k downloads), Qwen4-35B-A3B (runs on consumer GPUs via llama.cpp/SGLang; LiteRT-LM; 128K context claimed), Qwen3.8-Flash-Next (180B multimodal), Qwen-Image-2.1 (open image generation/editing foundation model), Qwen-SVG (unified vision-language-audio generation via code), Qwen3-TTS (speech generation with voice design/cloning), plus Qwen3Guard (safety guardrail model, per https://qwenlm.github.io/blog/ — note blog redirects to qwen.ai). 471 models in the org.
- **Gemini API free tier (verified https://ai.google.dev/gemini-api/docs/pricing)**: Free tier = limited model access, free input/output tokens, Google AI Studio access; caveat: free-tier content "used to improve our products" — fine for demo data, not for sensitive user data. Paid tier adds higher rate limits, context caching, Batch API (50% cost reduction). Gemini Carbon (top reasoning model) NOT on free tier. Warning seen on page: Gemini 4 cache-write pricing changes starting Jan 12, 2027.
- **Groq (verified https://console.groq.com/docs/rate-limits)**: free "Dev" tier with RPM/RPD/TPM/TPD limits (org-level); capabilities per docs nav: text generation, speech-to-text, text-to-speech, OCR & image recognition, reasoning, structured outputs, tool use, prompt caching. Fast-inference niche; exact free-tier numbers UNVERIFIED (requires account).
- **Hugging Face Inference**: org page verified; free-tier specifics UNVERIFIED (account required).

### Data / APIs (no-key or free)
- **Open-Meteo (verified https://open-meteo.com/en)**: free weather API, NO API key, no sign-up; 30+ models (ECMWF, NOAA, etc.), forecasts to 10 days, historical ERA5 from 1940, hourly, JSON, CC BY 4.0. Caveat: fair-use rate limits on free tier (unspecified on page).
- **Overpass API / OpenStreetMap (verified https://overpass-turbo.eu/)**: free OSM query API (POIs, buildings, streets); editor + query forms public. Caveat: public instances are shared/fair-use; heavy demo traffic should be cached.
- **GDELT (verified https://www.gdeltproject.org/)**: free global news monitoring, 100+ languages, near-realtime, open data firehose; supported by Google Jigsaw. Caveat: massive datasets — query the DOC/GDELT API rather than raw dumps in a hackathon.
- **College Scorecard (verified https://collegescorecard.ed.gov/)**: free US college data (costs, graduation, earnings by institution/field of study — page lists 350+ major categories). Fits GradBuddy-track "paying for education" projects.
- **public-apis list (verified https://raw.githubusercontent.com/public-apis/public-apis/master/README.md)**: 52 categories (Animals through Weather) incl. Animals, Books, Calendar, Events, Food & Drink, Geocoding, Government, Health, Music, News, Open Data, Transportation, Weather — curated free/no-auth API directory; reliability varies per API (community-maintained).
- **Wikipedia/Wikidata API (verified in use)**: https://en.wikipedia.org/w/api.php — search + content APIs free, no key; used throughout this research.
- **GTFS transit feeds**: general knowledge — most US agencies publish free GTFS-RT/GTFS feeds (e.g., via agency developer portals); specific feed URLs NOT verified this session (mobilitydatabase.gtfs.org failed DNS from this machine). Mark per-city before build.
- **Idealist API (verified https://www.volunteermatch.org/)**: "API & Integrations — Search Module, Volunteer Engagement Pages" offered; access terms UNVERIFIED (likely partner-gated).
- **GradBuddy Plan API (verified https://uat.gradbuddy.io/developers)**: post student costs/grants/loans -> get plan + co-branded link; free for nonprofits and schools.

### Sponsor perk stack (free resources Cosmo Hacks participants can claim — verified https://www.cosmohacks.com/)
- n8n: 1 month Cloud Pro (up to 500 participants; workflow automation; redeem by Jan 24 2027)
- Firecrawl: 10,000 credits (up to 1,000 claimants; web scraping -> LLM-ready data)
- Deployxa: free event hosting + 90 days after; credits for winners
- Formaloo: no-code forms; $500 credits for top-3 teams; CEO workshop Dec 19
- Adaption Labs: 500 credits + 3 months premium per participant; $1,000/member for winners
- DevSwarm: 1 month Pro participants / 1 year winners; Mobbin: 3 months Pro participants / 1 year winners (design inspiration)
- MeDo: 300 sign-up credits + 10% off; ProtoFlow: $25 credits/participant; Tin Computer: $300 credits first-100 (18+); .xyz: free 1-yr domain up to 350; CodeCrafters VIP (winners); PCBWay $10-off codes
- Caveat: limited quantities/eligibility (e.g., Tin 18+, Agentboxd 16+); claim early — "first 100/first 350" caps.

### Infrastructure for demos
- Local vLLM (team): unlimited local inference for chat/summarization/RAG/structured outputs — no rate limits, no cost, works offline in demo.
- Browser-native APIs (general knowledge, no verification this session): Web Speech API (speech recognition/synthesis) — zero-cost live voice demos; mark as standard but re-verify browser support at build time.

## 6. Technical capability scan — what's demo-able in a 4-week build

### Live-demo-able with team's local vLLM + open-weight Qwen (capability families verified via HF/Qwen blog fetches)
- **Conversational AI / tutoring / Q&A**: chat, summarization, structured outputs — core strength; local = zero-latency-cost, offline-safe demo. (Qwen4 family, 128K context on Qwen4-35B-A3B per HF org page.)
- **Vision**: Qwen4 57B and Qwen3.8-Flash-Next are Image-Text-to-Text (multimodal) — live image analysis (scan a flyer/poster/whiteboard/syllabus -> structured data) is demo-able; Qwen-Image-2.1 adds image generation/editing if the project needs visual output.
- **Voice**: Qwen3-TTS (speech generation, voice design/cloning) + any STT (Groq speech-to-text on free tier, or browser Web Speech API) — realtime voice agent demo is feasible; complexity caveat: audio plumbing (see FaceTimeOS's virtual-audio-device pattern) is the risky part.
- **Agents / tool use**: function calling + structured outputs are table stakes in current open-weight families; Groq docs list "Tool Use" and "Structured Outputs" as first-class; multi-step agent demos (book, classify, route, summarize) are buildable in 4 weeks with a small tool surface.
- **RAG**: embeddings + vector search over campus docs (syllabi, dining menus, club lists) — standard pattern; pair with local LLM for cost-free demo.
- **Safety guardrails**: Qwen3Guard exists as a dedicated open safety-classification model (Qwen blog) — usable for moderation features without building from scratch.

### Pre-computed / cached (recommended for demo reliability)
- Heavy CV inference on student hardware: cache results for sample inputs (Baddy Buddy pattern — "inference took FOREVER on our MacBooks... stuck with cached results for the sample videos").
- Long-running agents, batch classifications, dataset preprocessing: precompute before demo day; keep live path thin.
- Realtime voice/dialogue: if network is risky at demo, pre-record and show live as fallback (FaceTimeOS team hit "no WiFi at hackathon" — plan for it).

### Free-tier fallbacks if local GPU is busy
- Gemini free tier (verified above) — caveat: data used to improve products; don't put sensitive demo data through it.
- Groq Dev tier — fast inference for voice/OCR/structured-output steps; exact limits need an account (UNVERIFIED numbers).
- Caveat both: hackathon-week traffic spikes can throttle free tiers; keep local vLLM as primary path.

### Capability bets that map to rubric
- [INFERENCE] "Technical implementation" + "Presentation" criteria reward: a visible AI decision loop (input -> model -> structured action -> UI), explained architecture, and honest tradeoff narration (the verified winners all narrated tradeoffs: cached inference, tool-wrapping weak clicking, REST-first parallel build).
- [INFERENCE] Fresh-capability combos (vision+voice+agent in one student-life flow) score "Creativity" without requiring novel model research — the novelty is in the application pattern.

## 7. Gaps & UNVERIFIED items (explicit)
- Devpost rules page (cosmohacks.devpost.com/rules): Cloudflare-blocked; canonical rules fetched from cosmohacks.com/rules.html instead. Exact Devpost form fields UNVERIFIED.
- Google News headline items (sections 2, 3): article bodies NOT fetched (Google News redirect links are JS-based; publisher site searches partially blocked — Rice 406, Pepperdine DNS, Colby 403, Khoury DNS). Headlines + sources + dates verified via Google News RSS on 2026-12-21; treat underlying numbers as UNVERIFIED until the article is fetched.
- WCH and Chicken Bot Pie FRC 3082 sponsor URLs: not present in homepage link extraction.
- GTFS feed specifics per city: not verified this session.
- Groq/HF free-tier exact quotas: account-gated, UNVERIFIED.
- Reddit threads (r/college etc.): blocked to this machine (403 + JS shell) — no direct user-complaint quotes captured; competitor gaps are labeled inference from fetched product pages.