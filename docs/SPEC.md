# Order Desk: product and technical spec

## 1. One-liner and users
A human-in-the-loop voice order desk for small food sellers who take orders by call and WhatsApp and miss some of them.
- Customer: orders in English, Hindi, Bengali, Hinglish or Benglish by WhatsApp voice note, text or a simulated call. Gets spoken confirmations and updates in their own language.
- Owner (bakery, cafe, small restaurant): talks to the agent by voice (dashboard mic or WhatsApp voice note) to confirm, reject, mark ready, dispatch, delay, or relay a message. Hands are busy, kitchen is noisy.
- Core promise: the agent NEVER promises a time or availability by itself. The owner confirms first.

## 2. Priorities
- P0: customer order intake (voice/text) with slot filling; owner approval loop by voice and tap; customer status messages (confirmed, ready, out for delivery, delayed, unavailable) by Timbre voice note; persistence; five languages; eval harness with per-language numbers.
- P1: WhatsApp adapter; owner panel and customer tracker polish; missed-order recovery; 10-20 min "almost ready" heads-up; delay notices.
- P2: simulated inbound call screen (labelled simulated); spoken daily summary.
- Out of scope: sign recognition, voice cloning, realtime streaming STT, real telephony, payments, GPS tracking, LLM-owned dialogue.

## 3. Challenge rules to respect
- Synthetic or consented data only. No real Aadhaar/PAN/account numbers anywhere. Pilot phone numbers: team or volunteer numbers only, masked everywhere, never in repo, screenshots or video.
- Writeup must separate Gnani parts (Prisma STT, Timbre TTS) from non-Gnani parts (WhatsApp Cloud API, ffmpeg, any LLM fallback, frameworks).
- Claim only what is built and measured. Say "simulated" for simulated calls. Report bad numbers.

## 4. Architecture
```
Customer ──WhatsApp/web/sim──► Channel adapters ──► Engine ──► DB (Postgres)
Owner    ──WhatsApp/dashboard mic──►     │           │  ├─ dialogue (slot filling)
                                          │           │  ├─ state machine
                                          ▼           │  ├─ owner command parser
                                    Gnani wrappers    │  └─ outbox + approval
                                    (Prisma STT, Timbre TTS)
                                          ▲
                              Scheduler (DB-polled reminders)
Frontend: Owner panel (tablet-first) + Customer tracker (mobile-first, signed link)
```
Stack: FastAPI, SQLAlchemy 2, Alembic, Postgres (SQLite for local/tests), httpx, pydantic-settings, PyYAML, rapidfuzz, jiwer, ffmpeg (system binary), pytest, pytest-asyncio, respx, ruff. Frontend: React, Vite, TypeScript, Tailwind, shadcn/ui, Motion, react-router, TanStack Query, lucide-react, Vitest, Playwright.

## 5. Gnani contract (checked against docs.gnani.ai on Oct 28, 2026; RE-VERIFY before coding)
- Base URL https://api.vachana.ai. Auth header `X-API-Key-ID`.
- STT: POST /stt/v3, multipart `audio_file`, `model` (prisma-v3.0), `language_code` (hi-IN, bn-IN, en-IN, or indic-auto). Returns a transcript and detected language code. Max clip length and accepted formats: confirm in docs; send 16 kHz mono WAV.
- TTS: POST /api/v1/tts/inference, JSON {text, voice, model, language, speed, audio_config}. Returns WAV. Timbre v3.0 voices work with v3.0 only and v2.5 voices with v2.5 only. Hinglish voice candidate: Poorvi (v2.5). Bengali candidates: Kirra, Dhruva (v2.5). Confirm names and language codes from the voices page.
- MEASURED Nov 1, 2026 (9 real phone clips: 3 Hinglish, 3 English, 3 Benglish): `indic-auto` is UNRELIABLE for this product: Benglish came back as Hindi or even Telugu script, and English was transliterated into Devanagari or Tamil script. Fixed hints work well: bn-IN returned correct Bengali script for Benglish speech; hi-IN returned Devanagari with English words kept in Latin ("एक किलो chocolate cake कल शाम 5:00 बजे") and digits for many numbers; en-IN returned Latin with digits ("2 butter chicken and 4 naan"). Observed error: "teekha" came back as "ठीका". NEVER use indic-auto in production paths. Still to listen to: how Timbre pronounces Roman-script and mixed-script text.
- Agent Builder (calls): separate from the Speech APIs; see section 6 item 4. Verified pages: Trigger Test Call, Whitelisting Numbers, Dynamic Variables and Messages, Custom Integrations and Actions, Platform API introduction. Re-read them and the Update Agent page (post-call webhook, dynamicInitialMessageConfig) before coding. Unknown until measured: credit/minute cost of agent calls, which languages and LLM models agents support (Get Languages, Get LLM Models), latency of the Dynamic Messages round trip.
- Wrapper contract: `stt(audio_bytes, lang_hint=None) -> {text, detected_lang}`, `tts(text, lang, voice=None) -> wav_bytes`. Retry once on 5xx/timeouts, 10 s timeout, typed errors, never log keys. TTS cache key = sha256(text|lang|voice|model), stored in Postgres (size-capped) so restarts keep it.

## 6. Channels (behind one interface: receive(event) / send(party, message))
1. SimulatorChannel: in-app chat simulator with a customer pane and an owner pane. Works with no external services. Build this FIRST; all tests use it.
2. DashboardChannel: owner mic button and customer web voice-order button (browser records audio, uploads to backend).
3. WhatsAppChannel (Meta Cloud API): webhook GET verification and POST events; verify X-Hub-Signature-256; dedupe by message id; download media via the Graph API with the bearer token; convert OGG/Opus to 16 kHz mono WAV with ffmpeg before STT; send replies as audio (convert Timbre WAV to OGG/Opus or MP3, verify what WhatsApp accepts) plus a text caption. Test number limits: 5 verified recipients; free-form messages only within 24 h of the customer's last message, otherwise a pre-approved template is required. Owner = number in OWNER_PHONES. Handle the 24 h limit gracefully (log, show "needs template" in the panel, never crash).
4. CallChannel (real phone calls). PRIMARY route: Gnani Agent Builder (docs.gnani.ai, Agent Builder Platform API). Base https://api.inya.ai/platform, header `x-api-key` (key needs the `agents` permission; this is a DIFFERENT key and host from the Speech APIs), always pass `?environment=development` unless the key has production access. Flow: owner action creates a call outbox item -> backend POST /v1/agents/{botId}/trigger_call {phone, countryCode, name, clientReferenceId=<order_id>:<outbox_id>} -> Gnani calls OUR Dynamic Messages endpoint (POST /api/gnani-agent/initial-message with {conversation_id, mobile}) -> we return {"additional_info":{"inya_data":{"text":<greeting rendered from the per-language template>,"user_context":{order_no, items_summary, eta_minutes, mode, rider_name, lang}}}} with HTTP 200 (HTTP 400 = call is NOT placed; use this when no pending call item exists, as a safety check; 10 s timeout) -> the agent speaks and can run On-Call custom actions that POST to us (confirm, needs_callback, reschedule_request) -> a post-call webhook (POST /api/gnani-agent/post-call, verify a shared secret) reports the outcome; NO ANSWER triggers the WhatsApp/text fallback exactly once. ONE agent configured with up to three languages (en-IN, hi-IN, bn-IN; the docs allow three per agent; fall back to one agent per language if it misbehaves; Hinglish uses hi, Benglish uses bn) using the ready JSON in gnani/agent_configs/ (create and update via the Platform API; the dashboard Import schema is undocumented) and a tight system prompt: "Relay only the facts in user_context. Never invent times, prices or availability. For anything else say the shop will call back, and call the needs_callback action." Constraints from the docs: outbound only to WHITELISTED numbers (self-serve in the dashboard: Phone Numbers > Whitelisted, OTP verification), test calls are for testing not large-scale campaigns, and Dynamic Messages may need Gnani to enable it for the bot (ask them TODAY). Inbound calls need an imported Twilio number (non-Gnani) and are out of scope; offer "call me" instead: customer asks for a call, we trigger a call to their whitelisted number and the agent takes the order through an On-Call action `submit_order(order_text)` whose response drives the agent's next sentence (experimental, Stage C). Fallback route if Dynamic Messages cannot be enabled: static agent greeting plus a generic message, or a third-party telephony provider behind a TelephonyProvider interface (non-Gnani, disclose). Calls only to consenting volunteers whose numbers they verified themselves; no call recording by us; mask numbers; keep CALLS_ENABLED=false by default.

## 7. Data model (Postgres)
businesses(id, name, type[bakery|kitchen], config_json, auto_send_json, tz)
owners(id, business_id, phone_hash, passcode_hash)
menu_items(id, business_id, name, aliases_json{lang:[...]}, category, variants_json, unit[piece|kg|plate], prep_minutes, available, price_optional)
customers(id, business_id, wa_id_enc_or_hash, display_name, lang_pref, last_inbound_at)
orders(id, business_id, customer_id, channel, status, items_json, mode[pickup|delivery], address_text, requested_at, eta_ready_at, delivery_eta_minutes, rider_name, lang, created_at, updated_at)
order_events(id, order_id, type, payload_json, at)   -- append-only audit log
messages(id, business_id, order_id, party[customer|owner], direction[in|out], channel, text, audio_ref, lang, provider_msg_id UNIQUE NULLABLE, at)
outbox(id, order_id, to_party, template_key, slots_json, rendered_text, lang, state[draft|approved|sent|failed|cancelled], needs_template_bool, created_at, sent_at)
reminders(id, order_id, type[owner_nudge|almost_ready|delay_check], due_at, state[pending|done|cancelled])
audio_cache(key PK, wav_bytes, size, last_used_at)
gnani_usage(id, at, kind[stt|tts], units[audio_seconds|chars], est_credits, source[live_test|eval|pilot|prod|demo|spike], cache_hit_bool)
eval_runs(id, started_at, config_json, git_sha) / eval_results(run_id, lang, snr_db, metric, value, n)

## 8. Order state machine (single module; illegal transitions raise and are tested)
| From | Event | To |
|---|---|---|
| (new) | customer order parsed | AWAITING_OWNER (after missing slots are filled, max 4 clarification turns, else NEEDS_HUMAN shown to owner) |
| AWAITING_OWNER | owner ACCEPT (+ready_at/ready_in) | CONFIRMED |
| AWAITING_OWNER | owner REJECT | REJECTED |
| AWAITING_OWNER | owner UNAVAILABLE(item) | CUSTOMER_CHOICE (customer offered alternatives from the menu) |
| CUSTOMER_CHOICE | customer picks / declines | AWAITING_OWNER / CANCELLED |
| CONFIRMED | owner starts or time reached | PREPARING |
| PREPARING | almost-ready reminder fires (pickup orders) | ALMOST_READY |
| PREPARING/ALMOST_READY | owner READY (pickup) | READY |
| PREPARING/ALMOST_READY/READY | owner OUT_FOR_DELIVERY(eta, rider?) | OUT_FOR_DELIVERY |
| READY / OUT_FOR_DELIVERY | owner or customer confirms | COMPLETED |
| any non-final | cancel | CANCELLED |
DELAY is an event (adds minutes to eta, queues a delay message), not a state. Combined owner command "ready and delivery boy in 20 mins" = READY then OUT_FOR_DELIVERY in one transaction.
Owner silence: reminder to owner after 3 min; after 10 min send the customer "owner is busy, will confirm shortly" (template, no invented answer).

## 9. Customer dialogue (slot filling, deterministic)
Required slots: bakery = item, variant(flavour), weight_kg or quantity, date, time, mode (+ address if delivery), message_on_cake optional. Kitchen = items with quantity, modifiers (less spicy, no onion, ...), mode (+ address if delivery).
Ask ONE missing slot at a time in the customer's language. Always read back the full order and wait for yes. Reply language = detected language of the customer's last message (customer can switch). Item names matched with rapidfuzz against menu aliases; below threshold, ask.

## 10. Owner commands
Intents: ACCEPT(order_ref, ready_in|ready_at), REJECT(order_ref, reason?), UNAVAILABLE(order_ref, item), READY(order_ref, mode?), OUT_FOR_DELIVERY(order_ref, eta_minutes, rider?), READY_AND_DISPATCH(order_ref, eta_minutes), DELAY(order_ref, minutes), RELAY(order_ref, free_text), LIST(pending|today), SUMMARY.
order_ref: "order 12", customer name, "wo chocolate wala", or implicit when exactly one order is active; if two or more match, ask which.
Every customer-facing action is read back to the owner ("Rina ko bolunga: ... bhej doon?") and sent only on yes, unless that template has auto_send on. RELAY free text is never auto-sent.
Parsing: deterministic grammar over lexicon/owner_verbs.yaml first; LLM fallback only if enabled and only to classify intent/entities, never to write customer text.

## 11. Language handling and lexicon
Languages: en, hi (Devanagari), bn (Bengali script), hinglish (Roman Hindi + English), benglish (Roman Bengali + English). Hinglish/Benglish are code-mixed speech, not Prisma language codes. STT routing uses FIXED hints only: hi-IN for Hindi and Hinglish, bn-IN for Bengali and Benglish, en-IN for English. Known customer: use their stored lang_pref. Unknown customer (first message): run the candidate hints (bn-IN, hi-IN, en-IN) concurrently and pick the transcript with the best lexicon/menu match score; store lang_pref after a confirmed order. Owner: language preset in settings (one or two hints). Voice transcripts arrive in NATIVE script (Devanagari or Bengali) with English words in Latin and numbers as digits or words, so the lexicon is native-script first. Roman-script entries (typed Hinglish/Benglish on WhatsApp text) are a second, separate table used only for typed text.
Normalisation: NFC, lowercase Latin, strip punctuation, unify digits (Devanagari and Bengali digits to ASCII), parse times in all observed forms ("5:00 बजे", "5 pm", "पाँच बजे", "পাঁচটায়"), and keep alias lists for observed STT variants (e.g. ढाई/अढ़ाई/আড়াই, तीखा/ठीका, वेनेला/वनीला/vanilla, চকলেট/চকোলেট/chocolate). Fuzzy-match modifiers and items; never rely on exact spelling.
lexicon/ holds: numbers.yaml (0-100, hundreds, "dhai sau"), fractions.yaml (aadha/আধা/आधा, dedh/দেড়/डेढ़, dhai/আড়াই/ढाई, sava/सवा, paune/पौने, sade/साढ़े), units.yaml, time_words.yaml (aaj/kal/parson, subah/dopahar/shaam/raat, baje/টায়, minute/ghanta), modifiers.yaml (less spicy, no onion, extra...), owner_verbs.yaml, and templates/{lang}.yaml for customer messages with slots {eta_minutes, ready_time, rider, item, alternatives, order_no}.
Scope cap: quantities up to 100 plus common fractions. Native-speaker review is required for Bengali, Hindi, Hinglish and Benglish data before the eval is trusted.
TTS: reply with a voice matching the language; Benglish replies fall back to Bengali with English item names unless Phase 0 shows mixed text sounds fine. Record the decision in GNANI_NOTES.md.

## 12. API surface (all under /api)
GET /health; POST /simulator/send; POST /customer/audio, /customer/text; POST /owner/audio, /owner/text, /owner/orders/{id}/action; GET /owner/orders, /owner/orders/{id}; GET/PUT /owner/menu, /owner/settings; GET/POST /whatsapp/webhook; GET /track/{signed_token}; POST /outbox/{id}/approve; GET /eval/latest. Owner endpoints need a session from OWNER_PASSCODE login. Customer tracker uses an HMAC-signed, expiring token.

## 13. UI
Owner panel (tablet-first): Kanban board (New, Preparing, Ready, Out), card with channel badge, language tag, masked customer, items, timer; one-tap action buttons; mic button for voice commands with read-back dialog; missed-orders list; menu/prep-time settings; today summary; accuracy page (per-language WER and field accuracy from /eval/latest).
Customer tracker (mobile-first, no login): status timeline, ETA countdown ring, playable voice messages with captions, language chips (EN, हिं, বাং, Hinglish, Benglish), hold-to-talk voice order with waveform, reorder.
Quality: high contrast, large tap targets, Noto Sans Bengali/Devanagari, reduced-motion respected, small bundle, works on slow connections.

## 14. Security and privacy
Owner login (passcode, rate limited). WhatsApp signature verified. Signed tracking tokens expire. Raw customer audio purged after 48 h; keep transcripts. Phone numbers hashed or encrypted at rest, masked in UI and logs. Per-IP rate limits. Gnani credit guard (ledger + GNANI_CREDIT_BUDGET_TOTAL, GNANI_CREDIT_RESERVE, GNANI_DAILY_CREDIT_CAP) with a friendly "busy" message when exceeded.

## 15. Eval plan (headline credibility; run unattended)
Data: synthetic orders and owner commands generated from templates per language and config (target about 15 orders + 15 owner commands per language per config; split dev/test, never tune on test). Native-speaker review before use.
Audio: speak with several Timbre voices; degrade to phone band (resample 8 kHz, band-pass 300-3400 Hz, optional mu-law) and add noise at clean, 20, 10, 5 dB SNR (synthetic noise; optionally self-recorded kitchen noise).
Metrics per language and SNR: WER, CER (jiwer), per-field accuracy (item, variant, quantity/weight, date, time, mode, modifiers), exact-order accuracy, owner intent accuracy, entity accuracy. Store in eval_results; show on the accuracy page; include a "where it fails" list with real examples. Cap by the credit ledger (SPEC section 17); cache audio by hash.
Pilot (Phase 6): 2 businesses, up to 5 customers on the WhatsApp test number, consent obtained. Report prep-time prediction error (owner-set vs actual), count of follow-up "where is my order" messages, and short quotes. State the tiny sample size.

## 16. Golden seed cases (agents EXPAND these; native review required)
Order parsing (expected: structured fields):
- hinglish: "ek kilo chocolate cake kal shaam paanch baje" -> cake, chocolate, 1.0 kg, tomorrow, 17:00
- hinglish: "dedh kilo vanilla cake parson subah gyarah baje, upar Happy Birthday Rina likhna" -> vanilla, 1.5 kg, day after tomorrow, 11:00, message "Happy Birthday Rina"
- hinglish: "paune do kilo" -> 1.75 kg; "sawa kilo" -> 1.25; "sade teen kilo" -> 3.5; "dhai sau gram pastry" -> 250 g
- hinglish: "do paneer butter masala aur char roti, thoda kam teekha" -> paneer_butter_masala x2, roti x4, modifier less_spicy (order-level)
- hi: "डेढ़ किलो वनीला केक परसों सुबह ग्यारह बजे" -> vanilla cake, 1.5 kg, day after tomorrow, 11:00
- bn: "আমার আড়াই কেজি চকলেট কেক লাগবে, কাল বিকেল পাঁচটায়" -> chocolate cake, 2.5 kg, tomorrow, 17:00
- bn: "দুটো পরোটা আর একটা ডিমের কারি, ঝাল কম" -> parota x2, egg_curry x1, less_spicy
- en: "One and a half kilo chocolate cake tomorrow at five pm" -> chocolate cake, 1.5 kg, tomorrow, 17:00
- benglish: "arai kilo chocolate cake kal bikel panchtay lagbe" -> chocolate cake, 2.5 kg, tomorrow, 17:00
- benglish: "duto parota ar ekta dimer curry, jhal kom" -> parota x2, egg_curry x1, less_spicy
Owner commands:
- hinglish: "order tayyar hai, customer ko bolo delivery boy 20 mins mein delivery kar dega" -> READY_AND_DISPATCH, eta 20 (order implicit if exactly one active)
- hinglish: "Rina ka cake kal paanch baje tak ho jayega" -> ACCEPT, ready_at tomorrow 17:00
- hinglish: "chocolate khatam hai order 12 mein" -> UNAVAILABLE(order 12, chocolate)
- hinglish: "order 12 ready hai, pickup ke liye bol do" -> READY(order 12, pickup)
- hinglish: "das minute late hoga" -> DELAY 10 (ask which order if several active)
- hinglish: "kitne order pending hain" -> LIST pending
- hi: "ऑर्डर तैयार है, कस्टमर को बोलो डिलीवरी बॉय बीस मिनट में पहुँच जाएगा" -> READY_AND_DISPATCH, eta 20
- bn: "অর্ডার রেডি, কাস্টমারকে বলো ডেলিভারি বয় বিশ মিনিটে পৌঁছে যাবে" -> READY_AND_DISPATCH, eta 20
- benglish: "order ready, customer ke bolo delivery boy kuri minute e pouche jabe" -> READY_AND_DISPATCH, eta 20
- en: "Order 12 is ready, tell the customer the delivery boy will deliver in 20 minutes" -> READY_AND_DISPATCH(order 12, eta 20)
Ambiguity rules to test: "paanch baje" with no period -> ask or use business hours, always read back; two active orders + no ref -> ask which.

## 17. Credit budget (5,000 credits = INR 5,000 for the whole hackathon)
OFFICIAL pricing (Gnani API pricing page, confirmed by the Oct 31 usage log): STT (REST, WebSocket, batch) 27 credits per hour = 0.45 per minute; TTS 27 per 10,000 characters = 2.70 per 1,000. The dashboard rounds usage up slightly, so tests must tolerate +/-0.02. Rate limits: 60 requests per minute for STT REST, STT batch and TTS (shared per key); 20 concurrent WebSocket sessions. 1 credit = INR 1. Models measured: prisma-v3.0 (both STT rows), timbre-v2.5 (103 chars, 0.28) and timbre-v3.0 (111 chars, 0.30); both Timbre versions price about the same, so voice choice is not a cost decision. Re-measure the realtime stream and voice cloning before relying on these. Models measured: prisma-v3.0 (STT), timbre-v2.5 and timbre-v3.0 (TTS, same price within rounding). The Gnani Agents dashboard shows a SEPARATE pool of only 20 credits (unit unknown: could be rupees or minutes), distinct from the 5,000 speech credits. Real agent calls are therefore scarce: use them for rehearsed demo calls only, never for eval or the pilot, and cap them in code (GNANI_AGENT_CALL_CAP). Ask Gnani whether the 5,000 can fund agent calls or more agent credits can be granted. Agent Builder call cost is UNKNOWN: measure one call (balance before/after, minutes) in Phase 3b. A third-party telephony provider, if ever used, is billed separately.
Unit costs: TTS of an 80-char reply about 0.22; STT of a 6 s clip about 0.05. TTS dominates, so cache TTS.
Per order (nothing cached, rough): customer voice note 8 s (0.07) + about 4 agent voice messages of 100 chars (1.08) + owner commands 3 x 6 s (0.15) + 3 read-backs of 100 chars (0.81) = about 2.1 credits. Budget supports roughly 2,000 uncached orders, so credits are NOT the binding constraint.
Eval arithmetic: 300 items x about 80 chars = 24,000 chars of TTS (about 65 credits); 1,200 STT clips (300 x 4 SNR levels) x about 6 s = 120 min (about 60 credits). Full eval about 125 credits. Even 1,000 items at 4 SNR levels is about 400 credits, so size the eval by native-review capacity, not credits.
Allocation of the 5,000: dev/spikes/live tests 500; eval 1,000; pilot 500; demo and judge traffic 2,000; reserve 1,000 (untouched before Nov 8).
Ledger: every Gnani call writes gnani_usage (units, estimated credits, source, cache hit = 0). `GET /api/admin/credits` shows spent, remaining, by source. Use GNANI_COST_* env vars for estimates and reconcile against the dashboard weekly.
Rate limits: every Gnani wrapper uses a shared token bucket (default 50 requests per minute for TTS and 50 for STT, margin under 60) and retries HTTP 429 with exponential backoff and jitter. The eval runner throttles to this limit (1,200 STT calls takes 20+ minutes). DEMO_MODE caps live calls per IP and globally well below the limit and serves cached samples when exceeded.
Rules:
- Cache TTS by sha256(text|lang|voice|model); synthesise each eval item once and degrade locally (free) for every SNR.
- Pre-synthesise common template variants (ETA 10/15/20/30/45/60 min, ready, unavailable, busy, delay) for all five languages at deploy time.
- DEMO_MODE=true serves labelled cached samples, enforces per-IP and global rate limits, and refuses live Gnani calls once the demo slice is spent.
- Ask the human before any single job estimated above 100 credits. If remaining credits fall below the reserve, stop eval and pilot work and ask.