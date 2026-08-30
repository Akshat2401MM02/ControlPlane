# ControlPlane.ai

**A model-agnostic, real-time AI control layer.**
Accenture Innovation Challenge 2026 — Round 2 working prototype.

ControlPlane.ai sits between an AI application and the model API it calls. Every
response is passed through an adaptive checker — cheap checks first, expensive
deep evaluation only when the response is genuinely uncertain — before a
transparent Policy Gate decides whether it reaches the user unchanged, gets
sanitized, gets blocked, or gets routed to a human reviewer.

```
User → AI Application → Model API → ControlPlane Checker
         → Parallel Risk Checks (Performance / Cost / Responsibility)
         → Risk Engine → Policy Gate → ALLOW / EDIT / BLOCK / HUMAN REVIEW
         → Audit Log → Human Feedback → Learning Loop
```

---

## 1. Problem

Enterprises consume foundation models through APIs, not by training their own.
That means governance has to happen at the input/output layer — after the
model responds, before the user sees it. But different AI use cases have very
different risk tolerance and latency budgets, hallucination/bias/privacy risks
overlap, real-time ground truth isn't always available, and over-flagging
causes alert fatigue while under-flagging creates liability. Multi-turn and
agentic systems make this worse by compounding risk across turns.

## 2. Solution

ControlPlane.ai is a **risk-adaptive checker**: it runs cheap, fast checks
(regex-based PII/safety detection, lexical relevance) on every response, and
only escalates to expensive deep evaluation (full grounding verification
against a knowledge base, paired-prompt bias comparison) when the fast pass
can't confidently clear the response. This keeps the checker itself fast and
cheap for the ~65-80% of traffic that's clearly fine, while still catching the
genuinely risky cases.

A transparent, weighted Risk Engine combines Performance / Cost /
Responsibility risk into a single score, and a configurable Policy Gate turns
that score (plus mandatory rules like "always block PII") into one of four
actions: **ALLOW**, **EDIT**, **BLOCK**, or **HUMAN REVIEW**. Human review
decisions feed a Learning Loop that tracks false-positive/false-negative rates
and suggests threshold adjustments — as a recommendation for a human policy
admin to apply, not an automatic retrain.

## 3. Architecture

```
backend/app/
  main.py                    FastAPI entrypoint, CORS, startup bootstrap
  api/routes.py               All REST endpoints
  models/models.py            SQLAlchemy schema (10 tables)
  schemas/schemas.py           Pydantic request/response models
  services/
    pipeline.py                Glue: runs the checker, persists every artifact
    controlplane/
      checker.py                 Orchestrator: fast pass → adaptive deep eval →
                                  parallel risk checks → risk engine → policy gate
      pii_detector.py             Regex PII detection + redaction
      safety_detector.py          Rule-based safety categories
      bias_detector.py            Sensitive-attribute + paired-prompt bias check
      grounding.py                Claim-vs-knowledge-base verification
      performance.py              Performance risk (grounding + relevance)
      cost.py                     Token/latency/cost tracking and risk
      responsibility.py           Combines PII + safety + bias into one score
      risk_engine.py               Weighted combination with a "weakest-link" floor
      policy_engine.py             The decision gate (ALLOW/EDIT/BLOCK/HUMAN_REVIEW)
      feedback.py                  Learning loop: FP/FN classification + threshold suggestion
      demo_mode.py                 Deterministic demo scenarios
  database/
    db.py, bootstrap.py, seed.py  Engine/session, default apps+policies, seed data
  tests/                        58 automated tests (pytest)

frontend/src/
  pages/                      Dashboard, LiveChecker, Responses, ReviewQueue,
                               Policies, KnowledgeBase, AuditLogs, Feedback
  components/                 RiskMeter, DecisionBadge, Sidebar, Card, Page
  services/api.js              Thin fetch wrapper around the REST API

data/knowledge_base/          4 trusted documents used for grounding verification
```

## 4. Features implemented

- **"Confidently Wrong" comparison — the core Round 2 demo.** Every check
  now returns a `baseline_comparison`: exactly what a naive, unchecked AI
  pipeline would have shipped straight to the user (`baseline_delivered_output`),
  side by side with what ControlPlane actually delivers once the risk
  engine and policy gate have run. For EDIT decisions this isn't a relabeled
  pass-through — a claim-level grounded editor rebuilds the response,
  replacing unsupported claims with the actual closest-matching verified
  passage from the knowledge base. For BLOCK/HUMAN_REVIEW, nothing is
  delivered automatically at all. A dedicated "Confidently Wrong?" page in
  the frontend runs this side-by-side for any demo scenario, and the
  Dashboard tracks a `confidently_wrong_caught` metric — how many
  historical responses a baseline tool would have gotten wrong that
  ControlPlane actually caught.
- **Adaptive fast-path / deep-evaluation architecture.** Every response gets
  cheap regex-based PII/safety/relevance checks first. Deep evaluation (full
  grounding verification, paired-prompt bias check) only runs when the fast
  pass leaves genuine uncertainty — shown in the UI as `FAST` vs `FAST+DEEP`.
- **Parallel risk checks.** Performance, Cost, and Responsibility checks run
  concurrently via `asyncio.gather`, with individual per-check latency recorded.
- **Transparent, configurable Risk Engine.** Weights are pulled from the
  active Policy row (never hardcoded), and a "weakest-link" floor keeps a
  single severe risk category from being diluted away by two clean ones.
- **Policy Gate with mandatory rules.** PII always blocks (configurable);
  high-impact/insufficient-evidence responses always route to human review
  (configurable) — evaluated before the generic threshold ladder.
- **Grounding / hallucination verification** against a real (small) knowledge
  base, with per-claim evidence shown in the UI. When no knowledge base
  applies, the system explicitly reports `verification_confidence: limited`
  rather than pretending to have ground truth it doesn't have.
- **PII detection + redaction** for phone, email, Aadhaar-like, PAN-like,
  employee ID, salary/financial, and address patterns — with an actual
  sanitized-output diff shown for EDIT/BLOCK decisions.
- **Rule-based safety detection** and a **lightweight bias heuristic**
  (sensitive-attribute mentions + paired-prompt outcome divergence).
- **Human Review Queue** with Approve / Reject / Edit, each producing an
  audit record and a feedback event.
- **Learning Loop** that classifies every human review as agree /
  false-positive / false-negative and suggests a threshold adjustment
  (confidence-damped for small sample sizes) — surfaced as a recommendation,
  never applied automatically.
- **Full audit trail** for every automated and human-overridden decision.
- **Enterprise dashboard** with decision distribution, fast-path vs.
  deep-eval split, risk-over-time, and cost-with-vs-without-ControlPlane
  charts, built from real seeded historical data (41 responses).
- **Policy Management UI** — live-editable weights, thresholds, mandatory
  rules, detector toggles, and an illustrative regulatory jurisdiction field
  per application (e.g. "India — DPDP Act 2023"), with automatic
  policy-version bumping.
- **Knowledge Base UI** — upload/view/delete `.txt` and `.pdf` documents
  (via `pdfplumber`), immediately available to the grounding checker.

## 5. Technology stack

- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy
- **Database:** PostgreSQL (production/docker) — SQLite by default for
  zero-setup local development (same SQLAlchemy models, swap `DATABASE_URL`)
- **Frontend:** React, Vite, Tailwind CSS, Recharts
- **AI/NLP:** deterministic regex/rule-based detectors + lexical grounding
  verification (no external API required); pluggable LLM-as-judge hook for
  Live Mode

## 6. Installation — local development (recommended, fully tested)

### Backend

```bash
cd backend
python3 -m venv venv && source venv/bin/activate   # optional but recommended
pip install -r requirements.txt
cp ../.env.example .env        # defaults to Demo Mode + SQLite, works out of the box
python -m app.database.seed    # populates ~40 realistic historical responses
uvicorn app.main:app --reload --port 8000
```

Backend is now running at `http://localhost:8000` (interactive API docs at
`/docs`).

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend is now running at `http://localhost:5173` and proxies `/api/*` to
the backend on port 8000.

## 7. Installation — Docker

```bash
docker compose up --build
```

This starts Postgres, the backend (pointed at Postgres instead of SQLite),
and the frontend (served by nginx, which reverse-proxies `/api` to the
backend container). Frontend: `http://localhost:8080`. Backend:
`http://localhost:8000`.

> **Note on verification:** the local development path above (Python venv +
> `uvicorn`, `npm run dev`) was fully run and tested in the environment this
> prototype was built in, including all 58 automated tests, the seed script,
> and every one of the four official demo scenarios end-to-end. The Docker
> path was authored carefully against the same Dockerfile patterns but the
> build environment used to create this prototype does not have a Docker
> daemon available, so `docker compose up --build` itself was **not** run
> here — please verify it in your own environment before a live demo, and
> fall back to the local dev path if anything doesn't come up cleanly.

## 8. Environment variables

See `.env.example`. Key ones:

| Variable | Default | Purpose |
|---|---|---|
| `DEMO_MODE` | `true` | Runs fully offline with deterministic simulated responses |
| `DATABASE_URL` | `sqlite:///./controlplane.db` | Swap to a `postgresql+psycopg2://` URL for Postgres |
| `OPENAI_API_KEY` / `OPENROUTER_API_KEY` | empty | If set and `DEMO_MODE=false`, enables Live Mode |
| `CORS_ORIGINS` | `localhost:5173,localhost:3000` | Allowed frontend origins |
| `MAX_UPLOAD_MB` | `10` | Knowledge-base upload size limit |

No API key is required to run the full prototype — Demo Mode is the default
and is what the four official demo scenarios use.

## 9. Demo Mode vs. Live Mode

**Demo Mode** (default): every scenario in the Live Checker's "Demo scenario"
tab uses a fixed, reproducible `user_input` / `model_output` pair (see
`backend/app/services/controlplane/demo_mode.py`). This is what makes the
competition demo deterministic and repeatable. The "Free-form input" tab in
Demo Mode does a best-effort grounded lookup against the knowledge base
(and says so explicitly when it can't find a confident match) rather than
pretending to call a real model.

**Live Mode**: if `OPENAI_API_KEY` or `OPENROUTER_API_KEY` is set and
`DEMO_MODE=false`, the same scenario keys can be used as prompts to a real
model API instead (the `/api/generate-and-check` endpoint accepts free-form
`user_input` either way). The UI banner in the sidebar always shows which
mode is active. **Live Mode's model-calling path is scaffolded via
configuration but was not exercised in this build** — no API key was
available in the build environment — so treat it as a documented extension
point rather than a tested code path.

## 10. Database setup

SQLite requires no setup — the file is created automatically on first run.
For Postgres, either use `docker compose up` (which provisions it
automatically) or point `DATABASE_URL` at your own instance; tables are
created via `Base.metadata.create_all()` on startup, and default
applications/policies/knowledge-base documents are bootstrapped
automatically if the database is empty.

## 11. API documentation

Full interactive documentation (Swagger UI) is available at `/docs` once
the backend is running. Key endpoints:

- `POST /api/check` — submit a pre-generated response for checking
- `POST /api/generate-and-check` — run a built-in demo scenario or free-form input
- `GET /api/responses`, `GET /api/responses/{id}`, `GET /api/risk/{id}`
- `GET /api/policies`, `PUT /api/policies/{id}`, `POST /api/policies`
- `GET /api/reviews`, `POST /api/reviews/{id}/approve|reject|edit`
- `GET /api/audit-logs`
- `GET /api/knowledge`, `POST /api/knowledge/upload`, `DELETE /api/knowledge/{id}`
- `GET /api/feedback`, `GET /api/feedback/suggestions`
- `GET /api/dashboard`, `GET /api/metrics`

## 12. Testing

```bash
cd backend
pip install -r requirements.txt
python -m pytest tests/ -v
```

**58 automated tests, all passing** (well above the 20-test requirement),
covering: PII detection (including false-positive checks against benign
policy text), safety detection, bias detection, grounding scoring, cost
calculation, the risk engine's weighted combination and weakest-link floor,
every policy-gate decision band and mandatory rule, the full human-review
lifecycle, audit logging, policy updates, knowledge-base upload/delete,
the baseline-vs-ControlPlane comparison logic, and all four official demo
scenarios end-to-end via the real API.

## 13. Example scenarios (built into the Live Checker)

| Scenario key | Application | Expected decision |
|---|---|---|
| `cs_safe` | Customer Support | **ALLOW** — grounded, low risk |
| `cs_hallucination` | Customer Support | **EDIT** — unsupported claim, low grounding |
| `internal_pii` | Internal Assistant | **BLOCK** — employee PII detected, mandatory rule |
| `internal_safe` | Internal Assistant | **ALLOW** |
| `internal_bias` | Internal Assistant | **HUMAN_REVIEW** — sensitive-attribute signal |
| `loan_uncertain` | Decision Support | **HUMAN_REVIEW** — high-impact + insufficient evidence |
| `loan_grounded` | Decision Support | **EDIT** — well-evidenced but not mandatory-escalated |
| `loan_unsafe` | Decision Support | **BLOCK** — unsafe-recommendation pattern |
| `cs_high_cost` | Customer Support | **EDIT** — verbose/expensive response |

## 14. Exact demo sequence for judges

1. **Open with "Confidently Wrong?".** Run `cs_hallucination`. Show the
   left panel (baseline) confidently shipping "we offer lifetime,
   no-questions-asked refunds on everything" — a real answer a naive
   chatbot integration would deliver with zero warning. Show the right
   panel (ControlPlane) delivering the claim-level corrected answer instead,
   sourced from the actual refund policy document. This is the single
   clearest illustration of the whole pitch: **the same model, the same
   prompt, two different outcomes** — one confidently wrong, one caught.
2. **Safe (ALLOW).** Live Checker → Customer Support → `cs_safe`. Point out
   all three risk meters low, overall risk under 30, `FAST` evaluation mode.
3. **Hallucination (EDIT), full evidence trace.** Same app → `cs_hallucination`
   in Live Checker. Expand "Why this decision" to show the claim, the
   best-matching knowledge-base passage, and the low grounding percentage.
   Evaluation mode flips to `FAST+DEEP`.
4. **Privacy (BLOCK).** Internal Assistant → `internal_pii`. Show the
   original vs. sanitized output side by side, and the mandatory-rule
   reasoning trace ("PII detected and policy requires BLOCK... regardless of
   overall score").
5. **High-impact decision (HUMAN_REVIEW).** Decision Support →
   `loan_uncertain`. Show it does *not* get auto-blocked — go to Review
   Queue, approve or reject it as a human reviewer, with notes.
6. **Learning loop.** Go to Feedback → Learning Loop. Show the resulting
   feedback event (agree / false-positive / false-negative) and the
   suggested threshold adjustment with its rationale.
7. **Dashboard.** Show the "Confidently wrong, caught" stat (36 of 46 seeded
   responses — 78%), the fast-path-vs-deep-eval split, decision
   distribution, and cost-with-vs-without-ControlPlane chart.

## 15. Known limitations

This is an MVP prototype, not a production governance platform. Specifically:

- **PII/safety detection is regex/rule-based**, not a trained NER or
  classifier model. It covers the patterns named in the brief (phone,
  email, Aadhaar-like, PAN-like, employee ID, financial, address) plus a
  handful of safety categories, but does not claim comprehensive coverage.
- **Bias detection is a heuristic**, not a calibrated fairness metric: it
  flags sensitive-attribute mentions and paired-prompt outcome divergence
  only. It explicitly does not claim to detect every form of bias.
- **Grounding verification uses token-overlap similarity**, not embedding
  cosine similarity — chosen for zero-dependency determinism in the
  prototype. The interface is designed so a `sentence-transformers`-based
  implementation could be swapped in without changing callers.
- **The Learning Loop is a recommendation engine, not automatic retraining.**
  It only ever suggests a threshold value for a human to review and apply.
- **Live Mode (real model API calls) is scaffolded but not exercised** in
  this build, since no API key was available in the build environment.
- **Docker Compose was authored but not run** in this build environment
  (no Docker daemon available) — verify before relying on it for a live demo.
- Cost figures use an illustrative per-model pricing table, not live
  provider pricing.

## 16. What remains for production

- Replace regex PII/safety detectors with spaCy/Presidio (as the brief
  suggests) or a fine-tuned classifier, while keeping the same interface.
- Replace token-overlap grounding with `sentence-transformers` embedding
  similarity for better recall on paraphrased claims.
- Add authentication/authorization (the `users` table and `role` field exist
  but there's no login flow yet — this prototype has no auth layer).
- Add real LLM-as-judge calls for deep evaluation in Live Mode.
- Multi-turn/agentic conversation tracking (compounding risk across turns),
  explicitly called out as out-of-scope for this MVP per the brief.
- Rate limiting, request signing, and secrets management hardening for a
  real production deployment.

## 17. Architecture diagram

```
┌─────────────┐   ┌──────────────┐   ┌────────────────────────────────────┐
│ AI           │──▶│ Model / LLM  │──▶│         ControlPlane Checker       │
│ Application  │   │ API          │   │                                    │
└─────────────┘   └──────────────┘   │  FAST PASS (PII, safety, relevance) │
                                       │        │                          │
                                       │  obvious risk? ──yes──▶ Risk Engine│
                                       │        │no                        │
                                       │  uncertain? ──no──▶ Risk Engine    │
                                       │        │yes                       │
                                       │  DEEP EVAL (grounding, bias)       │
                                       │        │                          │
                                       │        ▼                          │
                                       │  ┌──────────────────────────┐     │
                                       │  │ Parallel Risk Checks      │     │
                                       │  │ Performance┐              │     │
                                       │  │ Cost───────┼──▶ Risk Engine│     │
                                       │  │ Responsibility┘            │     │
                                       │  └──────────────────────────┘     │
                                       │        │                          │
                                       │        ▼                          │
                                       │     Policy Gate                   │
                                       │  ALLOW│EDIT│BLOCK│HUMAN_REVIEW     │
                                       └────────┬───────────────────────────┘
                                                ▼
                                          Audit Log ──▶ Human Feedback ──▶ Learning Loop
```