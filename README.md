# Order Desk

A human-in-the-loop voice order desk for small food businesses (bakeries, cafes, restaurants) that take orders by call and WhatsApp and miss some of them. Built solo for Gnani AI's Great Indian AI Internship Challenge.

**Live demo:** [LIVE_URL] | **Video:** [VIDEO_URL] | **Author:** Greeshmanjali Chintalapudi (NIT Agartala)

## What it does
1. A customer places an order in Hinglish or English (text or voice). The agent collects the missing details one at a time (item, weight or quantity, date and time, pickup or delivery, address) and reads the order back.
2. After the customer confirms, the order goes to the **owner**, never straight to the kitchen. The agent never promises a time or availability by itself.
3. The owner confirms by voice or tap (accept with a time, reject, item unavailable, ready, out for delivery, delay). Anything customer-facing is read back to the owner first.
4. If an item is unavailable, the customer is offered menu alternatives and the order returns to the owner.
5. The customer gets updates as text and Timbre voice messages and can follow the order on a tracking page.

## What is real, and what is not
| Area | Status |
|---|---|
| Hinglish + English order intake, owner approval loop, state machine, outbox, reminders | Built and tested |
| Gnani Prisma v3.0 (STT) and Timbre (TTS) in the loop, fixed language hints | Built |
| Owner panel and customer tracker (React) | Built |
| Persistent backend (Postgres) and deployment | [VERIFY: deployed or local only] |
| Benglish (Bengali-script lexicon, experimental) | [VERIFY: merged or not] |
| Hindi and Bengali parsing | Limited; observed STT variants only, not fully reviewed |
| Order-update call | Demonstrated through a Gnani Agent Builder test call from the dashboard. NOT integrated with the order engine |
| WhatsApp, real telephony, payments, voice cloning | Not built |
| Evaluation harness | Built; results limited, see docs/WRITEUP.md |

Simulated parts are labelled "simulated" in the UI. No real customer data is used.

## Architecture
```
Customer (text/voice) --> FastAPI --> dialogue engine --> order + state machine (Postgres)
Owner (voice/tap)     -->            owner command parser --> outbox (read-back, approve)
                         |--> Gnani Prisma (STT)   |--> Gnani Timbre (TTS)
React: owner panel + customer tracker (signed link)
```
Gnani calls live only in `backend/app/gnani/`. Parsers are deterministic and data-driven from `lexicon/*.yaml`; no LLM writes customer messages (templates only).

## Setup (Windows, PowerShell)
```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
copy .env.example .env      # then fill in the values; never commit .env
cd frontend; npm install; cd ..
.\make.cmd check
```
Run the backend: `.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --port 8000`
Run the frontend: `cd frontend; npm run dev`
Live Gnani tests are skipped unless `ALLOW_LIVE=1` is set.

## Key environment variables
`GNANI_API_KEY_ID`, `GNANI_BASE_URL`, `DATABASE_URL` (SQLite locally, Postgres in production), `SIGNING_SECRET`, `OWNER_PASSCODE`, `FRONTEND_ORIGIN`, `DEMO_MODE`, `GNANI_CREDIT_BUDGET_TOTAL`, `GNANI_COST_STT_PER_MIN` (0.45), `GNANI_COST_TTS_PER_1K_CHARS` (2.70). Frontend: `VITE_API_BASE_URL`, `VITE_USE_MOCKS`. See `.env.example`.

## Tests
`.\make.cmd check` runs lint, type checks, backend unit/integration/golden tests and frontend tests (162 backend tests at last run). Golden tests cover order parsing and owner commands, including real transcripts from phone recordings.

## Deploy
Backend: Docker (`backend/Dockerfile`, includes ffmpeg) on Render with Neon Postgres. Frontend: Vercel (root `frontend`, with an SPA rewrite). Credit guard, per-IP rate limits and `DEMO_MODE` protect the API budget.

## Setup(for local run on your PC)

```bash
# 1. Create and activate a virtual environment at the repository root
python -m venv .venv

# Activate environment:
# Windows (cmd / PowerShell):
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

# 2. Install backend dependencies
pip install -r backend/requirements.txt

# 3. Install frontend dependencies
cd frontend && npm install && cd ..

# 4. Verify installation
make check   # or .\make.cmd check on Windows
```

## Environment Variables

Copy `.env.example` to `.env` and configure the following variables:

### Core & Server
| Variable | Default | Description |
|---|---|---|
| `TZ` | `Asia/Kolkata` | Local timezone for interpreting customer and owner times |
| `PUBLIC_BASE_URL` | `http://localhost:5173` | Public origin URL for backend links and CORS |
| `FRONTEND_ORIGIN` | `http://localhost:5173` | Allowed frontend origin for CORS |
| `DATABASE_URL` | `sqlite:///./dev.db` | Database connection URL (`sqlite:///...` or `postgresql://...`) |
| `SIGNING_SECRET` | *(required in prod)* | Secret key used to HMAC-sign customer tracking tokens (`/api/track/{token}`) |

### Gnani Speech & Platform APIs
| Variable | Default | Description |
|---|---|---|
| `GNANI_BASE_URL` | `https://api.vachana.ai` | Base URL for Gnani Prisma STT and Timbre TTS APIs |
| `GNANI_API_KEY_ID` | `""` | Gnani Speech API authentication key (loaded in backend only) |
| `GNANI_CREDIT_BUDGET_TOTAL` | `5000` | Total credit budget allocated for the hackathon |
| `GNANI_CREDIT_RESERVE` | `500` | Untouchable safety reserve credits |
| `GNANI_DAILY_CREDIT_CAP` | `""` | Optional daily cap on Gnani credit consumption |
| `GNANI_COST_TTS_PER_1K_CHARS` | `2.7` | Estimated credit cost per 1,000 TTS characters |
| `GNANI_COST_STT_PER_MIN` | `0.5` | Estimated credit cost per minute of STT audio |
| `GNANI_DASHBOARD_BALANCE` | `""` | Official Gnani dashboard balance for variance tracking |
| `DEMO_MODE` | `false` | When true, caps live Gnani calls at 2,000 credits and enforces stricter rate limits |
| `TTS_CACHE_MAX_MB` | `200` | Maximum disk/db cache size for synthesized TTS audio |

### Gnani Agent Builder (Telephony / Inbound Calls) (Future Scope - integration of already configured agents is yet to be done)
| Variable | Default | Description |
|---|---|---|
| `GNANI_AGENTS_BASE_URL` | `https://api.inya.ai/platform` | Base URL for Gnani Inya Agent Builder platform |
| `GNANI_AGENTS_API_KEY` | `""` | Platform API key with `agents` permission |
| `GNANI_AGENTS_ENV` | `development` | Deployment environment for trigger calls |
| `GNANI_AGENT_IDS` | `""` | Configured bot ID(s) |
| `GNANI_AGENT_WEBHOOK_SECRET` | `""` | Secret to authenticate post-call webhooks |
| `GNANI_AGENT_CALL_CAP` | `20` | Maximum permitted volunteer demo agent calls |
| `CALLS_ENABLED` | `false` | Master switch for outbound telephony calls |
| `CALL_ALLOWLIST` | `""` | Comma-separated list of consented volunteer phone numbers |

### Channels & Authentication(Future scope for WhatsApp integration)
| Variable | Default | Description |
|---|---|---|
| `OWNER_PASSCODE` | `""` | Passcode for owner web dashboard |
| `OWNER_PHONES` | `""` | Verified owner contact numbers |
| `WHATSAPP_TOKEN` | `""` | WhatsApp Cloud API token (Phase 3+) |
| `WHATSAPP_PHONE_NUMBER_ID` | `""` | WhatsApp Business Phone Number ID |
| `WHATSAPP_VERIFY_TOKEN` | `""` | Verification webhook token |
| `WHATSAPP_APP_SECRET` | `""` | App secret for signature verification |
| `GRAPH_API_VERSION` | `v21.0` | Meta Graph API version |
| `LLM_PROVIDER` | `none` | LLM fallback provider (`none`, optional and off by default) |
| `LLM_API_KEY` | `""` | Optional LLM API key |

## Limits
Voice quality and language coverage are strongest in Hinglish and English. Free-tier hosting can cold-start. Gnani API limit: 60 requests per minute per key. See docs/WRITEUP.md for measured results and failures.


