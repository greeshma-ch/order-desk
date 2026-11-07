# Order Desk: agent instructions (read first, every session)

Project: a voice order desk for small food businesses (bakeries, cafes, restaurants) in Tier-3 towns like Agartala. Customers order by WhatsApp voice note, text or a simulated call. The agent takes the order, tells the customer it will confirm with the owner, then talks to the OWNER by voice. The owner approves prep time, availability, ready and delivery messages, and the agent relays them to the customer in the customer's language.

Languages: English, Hindi, Bengali, Hinglish (Roman Hindi mixed with English), Benglish (Roman Bengali mixed with English).
Built solo for Gnani AI's Great Indian AI Internship Challenge. Internal finish: Nov 8, 2026. Official deadline: Nov 10, 2026, 11:59 PM IST. Nov 9 is buffer, no building.

## Read order
1. This file  2. docs/SPEC.md  3. docs/PHASES.md (only the CURRENT phase)  4. docs/GNANI_NOTES.md  5. docs/OPEN_QUESTIONS.md

## Hard rules
1. Work ONE phase at a time. Stop at the phase gate. Never start the next phase until the human says "phase N approved".
2. Gate protocol: run `make check` (and any phase-specific commands in docs/PHASES.md). Print a GATE REPORT with the real command output. Never claim "done" without green output. Never edit, delete or weaken a test to make it pass. If a golden case looks wrong, STOP and flag it for human review (native-speaker check needed).
3. Keys live in backend environment variables only. Never in frontend code, the repo, logs, screenshots or tests. Only `.env.example` is committed.
4. Gnani calls live ONLY in `backend/app/gnani/` (stt.py, tts.py). Before coding them, re-read docs.gnani.ai. If the docs differ from docs/SPEC.md section 5, the docs win: record the difference in docs/GNANI_NOTES.md. Never guess an endpoint, field or voice name.
5. Customer-facing messages come ONLY from (a) per-language templates with slots, or (b) owner-approved outbox drafts. Never let an LLM promise a time, price or availability.
6. The app must work with `LLM_PROVIDER=none`. Any LLM is an optional fallback behind one adapter (`backend/app/llm.py`), off by default, and disclosed as non-Gnani.
7. Times: store UTC, interpret and display in Asia/Kolkata. Relative times ("kal", "20 mins mein") are resolved at message arrival time.
8. Tests first for parsers and the state machine. Parsers are data-driven from `lexicon/*.yaml`. Adding or fixing a language edits data, not logic.
9. Eval honesty: keep a held-out test split, never tune on it, report failures. Do not inflate numbers.
10. Privacy: synthetic or consented data only. Never commit, log in plain text, or display a full phone number (mask to last 2 digits). Purge raw customer audio after 48 h. No Aadhaar, PAN, account or card numbers anywhere.
11. Do not claim more than is built: simulated calls are labelled "simulated"; the sign layer, voice cloning and realtime streaming are out of scope.
12. If blocked or ambiguous for more than 20 minutes, append the question to docs/OPEN_QUESTIONS.md and continue with unblocked work.
13. Credits are scarce (5,000 total for the whole hackathon). Every Gnani call goes through the credit ledger (table gnani_usage). Never run a live or eval job above the caps in docs/SPEC.md section 17 without asking the human first; ask before any run over 100 calls. Tests mock Gnani by default.
14. Real calls go through Gnani Agent Builder (SPEC section 6 item 4) and only to numbers in CALL_ALLOWLIST that the owners verified themselves (consenting volunteers). Agent-call credits are only 20: ask the human before EVERY live call, log each call and its credit cost, and refuse calls above GNANI_AGENT_CALL_CAP. The agent only relays facts from user_context and never invents times or availability. We never record calls, we mask numbers, label simulated calls as simulated, and keep CALLS_ENABLED=false by default. Any third-party telephony must be disclosed as non-Gnani.
15. Small commits, conventional messages (`feat:`, `fix:`, `test:`). No giant rewrites. No new dependencies without a one-line reason in the commit message.

## Repo layout
```
backend/app/{gnani,channels,engine,owner,db,api,eval}/   FastAPI, SQLAlchemy 2, Alembic
backend/tests/{unit,integration,golden,live}/
frontend/src/{owner,customer,shared}/                      React + Vite + TS + Tailwind + shadcn/ui + Motion
lexicon/*.yaml                                             numbers, units, time words, modifiers, owner verbs
lexicon/templates/{en,hi,bn,hinglish,benglish}.yaml        customer message templates
eval/                                                      generators, noise, runners
docs/
```

## Definition of done (any task)
Code + tests + `make check` green + docs updated if behaviour changed + no secrets + one-line note of what to test by hand.

## Parallel sessions
Read docs/PARALLEL_SESSIONS.md. Stay inside your owner folders. Never edit shared files (AGENTS.md, CLAUDE.md, docs/SPEC.md, docs/PHASES.md, docs/MANUAL_TESTS.md, Makefile, make.cmd, requirements, .env.example); write requests to docs/OPEN_QUESTIONS.md instead. Live Gnani tests and any real call or WhatsApp send run only when the human sets ALLOW_LIVE=1 for that command; live tests must skip otherwise.