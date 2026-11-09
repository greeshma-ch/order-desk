# Order Desk

A human-in-the-loop voice order desk for small food businesses (bakeries, cafes, restaurants) in Tier-3 towns like Agartala.

## Setup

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

### Gnani Agent Builder (Telephony / Inbound Calls)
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

### Channels & Authentication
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


