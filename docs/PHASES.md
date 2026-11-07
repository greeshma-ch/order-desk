# Phases, build prompts and gates

Dates below are the fixed plan (internal finish Nov 8, buffer Nov 9, official deadline Nov 10, 11:59 PM IST). If a phase slips, apply the cut lines instead of moving later phases.

| Phase | Dates | Gate day |
|---|---|---|
| 0 Foundations and spikes | Oct 31 - Nov 1 (closing) | Nov 1 |
| 1 Engine core (Hinglish + English) | Nov 1 - Nov 2 | Nov 2 |
| 2 Owner loop and state machine | Nov 3 - Nov 4 | Nov 4 (Hinglish slice demoable; deploy; record insurance screen capture) |
| 3 WhatsApp + persistent deploy | Nov 5 | Nov 5 |
| 3b Call agent (only if the Nov 4 noon go/no-go passes) | Nov 6 | Nov 6 |
| 4 Hindi, Bengali, Benglish | Nov 6 | Nov 6 |
| 5 UI + eval harness (eval runs overnight) | Nov 7 | Nov 7 |
| 6 Pilot, hardening, real eval | Nov 7 - Nov 8 | Nov 8 |
| 7 Submission | Nov 8 (submit tonight) | Nov 8 |
| Buffer, no building | Nov 9 | - | Slip a phase, never skip a gate. After each phase the agent prints a GATE REPORT, the human runs the matching list in docs/MANUAL_TESTS.md, then says "phase N approved".

Credits are measured (SPEC section 17): credits are not the constraint; time and native review are.

Gate protocol (every phase): 
1) `make check` green. 
2) Phase commands below green. 
3) `reviewer` agent finds no rule violations. 
4) GATE REPORT printed with real output. 
5) Human manual tests pass.

Cut order if time runs short: Stage C "call me" ordering, call Stage B actions, simulated call screen, motion polish, spoken daily summary, missed-order recovery, almost-ready heads-up. NEVER cut: eval harness, owner approval loop, five-language golden tests.

---
## Phase 0: Foundations and spikes (Oct 31 - Nov 1, closing)
Goal: repo runs, CI-style checks exist, Gnani round trip works, language behaviour is measured, hello-world deployed.
Build prompt:
> Read AGENTS.md and docs/SPEC.md. Scaffold the monorepo per AGENTS.md layout: FastAPI backend with SQLAlchemy 2 + Alembic (SQLite locally, Postgres via DATABASE_URL), pytest with markers (unit, integration, golden, live), ruff; React + Vite + TS + Tailwind + shadcn/ui frontend with Vitest and Playwright; the Makefile already exists, make `make check` pass. Implement backend/app/gnani/stt.py and tts.py per SPEC section 5 after re-reading docs.gnani.ai (record differences in docs/GNANI_NOTES.md), with retries, timeouts, typed errors, a Postgres-backed TTS cache and a daily call budget guard. Add the gnani_usage credit ledger, GET /api/admin/credits and the guards from SPEC section 17. Measure credits per STT second and per TTS character and record them in docs/GNANI_NOTES.md. Add /api/health with a DB check. Add scripts/spike_languages.py that takes a folder of sample clips and prints, per clip, detected language code and transcript for indic-auto vs fixed language codes, and speaks 10 mixed sentences via Timbre to WAV files. Write findings to docs/GNANI_NOTES.md. Deploy hello-world backend and frontend.
Automated gate:
- `make check`
- `pytest -m unit` : wrapper tests with respx mocks (success, 5xx retry once, timeout, bad key, budget exceeded, cache hit skips network); health endpoint test; migration up/down test.
- Ledger tests: a call writes usage; a cache hit writes 0; exceeding the cap or reserve blocks live calls with a friendly error; budget math test.
- `pytest -m live -k smoke` (max 3 real calls): TTS "namaste" returns valid WAV; STT of that WAV returns non-empty text.
- Deployed `/api/health` returns 200 and DB ok.
Manual: MANUAL_TESTS.md section P0.

## Phase 1: Engine core, Hinglish + English (Nov 1 - Nov 2)
Goal: deterministic parsers and customer slot filling work for Hinglish and English; orders persist.
Build prompt:
> Implement lexicon loading (lexicon/*.yaml) and normalisation per SPEC section 11 for hinglish and en only, following the MEASURED STT behaviour there (fixed language hints, mixed scripts, no indic-auto). Add the real spike transcripts as golden fixtures with the intended parse, and add alias lists for observed STT variants. Implement number, fraction, unit, date, time and modifier parsers (backend/app/engine/parse/). Write golden tests FIRST in backend/tests/golden from SPEC section 16 and expand to at least 40 order utterances for hinglish and 25 for en, including negatives and ambiguities. Implement the menu model, fuzzy item matching, the customer slot-filling dialogue (SPEC section 9), order creation with order_events, and the SimulatorChannel text path. Do NOT add owner logic yet.
Automated gate:
- `make check`
- `pytest -m golden` : all hinglish/en order cases pass; report pass rate per category (numbers, fractions, dates, times, modifiers, items). Target 100% on seed cases, at least 90% on expanded set; every failure listed.
- `pytest -m integration -k dialogue` : full text conversation in simulator produces the expected order row; missing slot asked one at a time; read-back required; fourth failed clarification -> NEEDS_HUMAN; idempotent re-send does not duplicate.
Manual: P1.

## Phase 2: Owner loop and state machine (Nov 3 - Nov 4)
Goal: the human-in-the-loop flow works end to end in the simulator with voice and tap.
Build prompt:
> Implement the order state machine (SPEC section 8) in one module with transition tests. Implement the outbox with draft/approve/send and per-template auto_send. Implement owner intents and the deterministic grammar from lexicon/owner_verbs.yaml (hinglish and en), order_ref resolution with ambiguity questions, owner read-back confirmation, customer templates (lexicon/templates/*.yaml) rendered with slots, reminders table plus a DB-polling scheduler (owner nudge at 3 min, customer busy notice at 10 min). Wire audio: owner and customer audio endpoints call Prisma then the same text pipeline; replies are Timbre audio with caption. Simulator UI: customer pane and owner pane, minimal styling, tap buttons as fallback to voice.
Automated gate:
- `make check`
- `pytest -m unit -k state_machine` : every legal transition passes; every illegal transition raises; READY_AND_DISPATCH is atomic.
- `pytest -m golden -k owner` : all hinglish/en owner cases from SPEC section 16 plus at least 30 expanded; entity accuracy report.
- `pytest -m integration -k flow` : scripted scenario: customer order -> agent says it will confirm -> owner accepts by voice command text -> read-back -> yes -> customer gets confirmation with correct ETA -> owner "order tayyar hai ... 20 mins" -> read-back -> yes -> customer gets out-for-delivery message with 20 min. Also: unavailable item flow; reject flow; two active orders ambiguity; owner silence reminders (use a fake clock).
- `pytest -m live -k owner_audio` (max 4 calls): one spoken owner command through real Prisma/Timbre.
Milestone: Hinglish vertical slice demoable in the simulator by the end of Nov 4.
Manual: P2.

## Phase 3: WhatsApp adapter + persistent deploy (Nov 5)
Goal: real WhatsApp voice notes in and out on the test number; backend deployed with Postgres and survives restarts.
Build prompt:
> Implement WhatsAppChannel per SPEC section 6: webhook verification, X-Hub-Signature-256 check, message-id dedupe, media download, ffmpeg conversion (OGG/Opus <-> WAV/MP3; verify accepted outbound formats in Meta docs), send text and audio replies, 24 h window handling with needs_template flag, owner detection via OWNER_PHONES. Mask phone numbers everywhere. Deploy to the chosen host with Postgres; add per-IP rate limits, keep-warm ping instructions, and the daily call budget guard. Keep the Simulator working as a fallback; never hard-depend on WhatsApp.
Automated gate:
- `make check`
- `pytest -m integration -k whatsapp` : recorded webhook fixtures (text, voice note, duplicate, bad signature, status update) behave correctly; no phone number appears unmasked in logs (test greps captured logs).
- `pytest -m integration -k restart` : create orders and reminders, restart app/session, state intact and reminders still fire.
- Deployed health 200; webhook verification handshake passes.
Fallback if WhatsApp setup exceeds half a day: keep Simulator + dashboard voice as the demo path and say so plainly in the writeup.
Manual: P3.

## Phase 3b: Call agent on Gnani Agent Builder (Nov 6, only if go/no-go passes; the dashboard spike starts as early as possible)
Goal: the system places a real phone call through a Gnani agent when the owner marks an order ready or out for delivery; the call speaks the right message in the customer's language; the outcome flows back into the order. Counts as Gnani usage.
Spike FIRST (today, 1 hour, no code): in the Agent Builder dashboard whitelist your own number (OTP), create a notifier agent from a template, set a greeting, trigger a test call to yourself, hear it. Ask Gnani (Discord/support) to enable Dynamic Messages for the bot. Check Get Languages and Get LLM Models and note what is available.
Go/no-go: by the end of Nov 3 a test call to your own phone works and Dynamic Messages is enabled. If Dynamic Messages is not enabled by Nov 4 noon: ship static-greeting calls plus a WhatsApp message, or the simulated call screen, and say so plainly.
Build prompt:
> Implement CallChannel per SPEC section 6 item 4 using the Gnani Agent Builder Platform API. Read the docs pages listed in SPEC section 5 first and record differences in docs/GNANI_NOTES.md. Stage A: call outbox items trigger POST /v1/agents/{botId}/trigger_call (environment from GNANI_AGENTS_ENV, clientReferenceId = order_id:outbox_id, botId chosen by language from GNANI_AGENT_IDS); implement POST /api/gnani-agent/initial-message returning the exact JSON shape (text + user_context) rendered from lexicon/templates, returning 400 when no pending call item exists or the number is not on CALL_ALLOWLIST; implement POST /api/gnani-agent/post-call (shared-secret check) that records call events in order_events and sends the WhatsApp/text fallback once on NO ANSWER. Stage B: On-Call custom actions confirm, needs_callback, reschedule_request hit POST /api/gnani-agent/action and update the order. Stage C (only if time remains): "call me" ordering with submit_order(order_text) feeding the same deterministic parser and returning the next sentence for the agent. Start from gnani/agent_configs/ (ready JSON for create, update, post-call webhook, trigger call; see its README) and keep the agent prompt there (relay only user_context facts, never invent). Respect CALLS_ENABLED and CALL_ALLOWLIST, no recording, masked numbers, and the credit ledger.
Automated gate:
- `make check`
- `pytest -m integration -k calls` (Gnani Agents API mocked with respx): trigger_call body, headers and environment are correct; initial-message returns 200 with text and user_context in each of five languages when a pending item exists and 400 when none; non-allowlisted number refused before any API call; CALLS_ENABLED=false places nothing; post-call webhook rejects a bad secret, is idempotent, and NO ANSWER triggers exactly one fallback message; actions update order state; 10 s response-time budget test for initial-message.
- `pytest -m unit -k call_events` : call state mapping.
- Call-cap tests: calls above GNANI_AGENT_CALL_CAP are refused with a clear error; every call writes a ledger row.
- One real call (max 1) to your own whitelisted number, with its credit cost logged in GNANI_NOTES.md. The agent dashboard shows only 20 credits, so real calls are for rehearsed demos only.
Manual: P3b.

## Phase 4: Languages: hi, bn, benglish + reply voices (Nov 6)
Goal: all five languages parse, reply and speak, by data not code.
Build prompt:
> Extend lexicon/*.yaml and lexicon/templates/ for hi, bn and benglish using the Phase 0 spike findings. Add language detection routing from Prisma's detected language plus script/Roman heuristics. Choose reply voices per language per GNANI_NOTES.md. Expand golden tests: at least 30 order and 20 owner cases per new language, with negatives. Do not add language-specific branches in code; if you must, explain why in the commit. Mark every Bengali/Hindi/Benglish case `needs_native_review` until the human clears it.
Automated gate:
- `make check`
- `pytest -m golden` : per-language pass-rate table printed; target at least 90% on reviewed cases; every failure listed (do not hide failures).
- `pytest -m unit -k templates` : every template exists for all five languages and every slot renders; no raw `{slot}` leaks; Bengali/Devanagari strings are valid UTF-8 and normalised.
- `pytest -m live -k tts_languages` (max 6 calls): one reply per language returns valid audio.
Manual: P4 (native-speaker review is mandatory).

## Phase 5: UI + eval harness (Nov 7)
Goal: both panels look and feel finished; the eval runs unattended and fills the accuracy page.
Build prompt:
> Frontend: build the owner panel and customer tracker per SPEC section 13 using shadcn/ui, Tailwind and Motion; warm high-contrast design, Noto Sans Bengali/Devanagari, reduced-motion support, PWA manifest, small bundle. Backend/eval: implement eval/ per SPEC section 15: template generators per language and config, Timbre synthesis with several voices, phone-band + noise degradation (ffmpeg or scipy), runner that calls Prisma and the parsers, metrics via jiwer and field comparisons, results stored in eval_results, /api/eval/latest, and the accuracy page. Throttle to the Gnani rate limit (SPEC section 17) with retry on 429. Respect the credit ledger and SPEC section 17: synthesise each item once, degrade locally, run in the three stages, and print the credit estimate before each stage.
Automated gate:
- Rate-limit tests: token bucket never exceeds the configured requests per minute under a burst; HTTP 429 is retried with backoff and then raises a typed error.
- `make check`; `cd frontend && npm run e2e` : Playwright flows (owner login, board renders, status change moves a card, tracker shows timeline, language chips switch UI, Bengali/Devanagari text visible, no console errors); axe accessibility check on both panels (no critical violations).
- `pytest -m unit -k eval` : degradation preserves duration within tolerance and hits target SNR within 1 dB; WER/CER known-answer tests; metrics aggregation test.
- Eval dry run on 10 items per language (mock Gnani) completes and fills the page; one real small run (<= 60 calls) logged with its credit cost.
- Lighthouse mobile performance score recorded (note value; fix anything below 70).
Manual: P5.

## Phase 6: Pilot, hardening, real eval (Nov 7 - Nov 8)
Goal: real owner trials, full eval numbers, safety net.
Build prompt:
> Add the 10-20 min almost-ready heads-up (ready time minus customer travel buffer, asked at order time), delay notices, missed-order recovery list with one-tap recover (template-aware), audit/export of pilot metrics (prep-time error, follow-up message count), data purge job (audio > 48 h), error pages, a clear banner when the Gnani credit cap is exceeded. Run the staged eval overnight within the SPEC section 17 allocation. Fix only bugs found in the pilot; no new features.
Automated gate:
- `make check`; `pytest -m integration -k purge` (old audio deleted, transcripts kept); `pytest -m integration -k reminders` (heads-up timing with fake clock; no duplicates after restart).
- Full eval finished: results table by language x SNR present; failure examples listed.
Manual: P6 (pilot with real owners and customers).

## Phase 7: Submission (Nov 8; Nov 9 buffer, no building; official deadline Nov 10, 11:59 PM IST)
Goal: shipped, explained, posted.
Build prompt:
> Write README (setup, env, run, test, deploy, no keys), docs/WRITEUP.md (problem, architecture, what is Gnani vs not, limits, eval tables, pilot results with sample size, honest failures, member role), and a demo script for the 60-second video. Freeze features. Verify the deployed app end to end.
Automated gate: `make check`, `make e2e`, `git secrets`-style grep for keys and phone numbers (test fails if any found), deployed health 200, fresh-clone setup works from README.
Manual: P7.