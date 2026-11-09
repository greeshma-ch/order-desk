# Gnani notes (agents append here)
Record every difference between docs.gnani.ai and docs/SPEC.md section 5, with date. Record measured behaviour: transcript script for mixed speech, supported language codes, voice names, limits, latency, credit cost per call.

## Measured & Official Pricing (Updated Nov 1, 2026 per SPEC section 17)
- **Official STT Pricing** (REST, WebSocket, batch): 27 credits per hour = 0.45 credits per minute (reconciled from playground observation of 0.50).
- **Official TTS Pricing**: 27 credits per 10,000 characters = 2.70 credits per 1,000 characters.
- **Usage Tolerance**: Dashboard rounds usage up slightly; tests must tolerate +/-0.02.
- **Rate Limits**: 60 requests per minute shared between STT REST, STT batch, and TTS (shared per key); 20 concurrent WebSocket sessions.
- **Token Bucket**: Client wrappers enforce a shared token bucket defaulting to 50 RPM for STT and 50 RPM for TTS with exponential backoff on HTTP 429 raising `GnaniRateLimitError`.
- Playground usage log (Oct 31, 2026, 2-decimal rounding):
  - prisma-v3.0: 0.18 min -> 0.09; 0.08 min -> 0.04
  - timbre-v2.5: 103 chars -> 0.28 (~2.72 per 1,000 chars)
  - timbre-v3.0: 111 chars -> 0.30 (~2.70 per 1,000 chars)
- 1 credit = INR 1. Starting balance 5,000.00; 4,999.29 after four playground calls.
- Separate Gnani Agents pool: 20 credits (unit unknown, cost per call to be measured in Phase 3b).

## Phase 0 Spike Findings & Wrapper Implementation (Nov 1, 2026)
> [!IMPORTANT]
> The automated run of `scripts/spike_languages.py` executed in **MOCK MODE** (no live `GNANI_API_KEY_ID` configured). All behavioral and quality observations below are explicitly marked **UNVERIFIED** until a live run with real credits is performed and listened to by a human.

- **STT Contract**: `POST /stt/v3` with multipart `audio_file` (16 kHz mono WAV), `model="prisma-v3.0"`, `language_code="indic-auto"` (fallback/hint: `hi-IN`, `bn-IN`, `en-IN`). Auth header `X-API-Key-ID`. 10s timeout, retry once on 5xx or network timeout.
- **TTS Contract**: `POST /api/v1/tts/inference` with JSON `{text, voice, model, language, speed, audio_config}`. Auth header `X-API-Key-ID`. Supports both direct binary WAV/PCM and JSON base64 `audio_content`.
- **WAV Packaging Difference (Nov 1, 2026)**: SPEC section 5 assumes Timbre returns WAV bytes directly. Under `audio_encoding: "LINEAR16"`, Timbre returns raw headerless 16 kHz 16-bit mono PCM. `backend/app/gnani/tts.py` implements `ensure_wav_container()` which detects whether the payload starts with `b"RIFF"`, and if not, prepends a standard 44-byte WAV header before caching and returning so downstream callers (STT, audio players, browser) receive a compliant WAV file.
- **Selected Voices (v2.5 Catalog - Sources & Verification Status)**:
  - Hindi & Hinglish: `Poorvi` (Source: `docs.gnani.ai/timbre-voice-engine/voices` and `SPEC.md` section 5 - Timbre v2.5 Hinglish). **Status: [UNVERIFIED - pending live listen]**.
  - Bengali & Benglish: `Kirra` (Source: `docs.gnani.ai/timbre-voice-engine/voices` and `SPEC.md` section 5 - Timbre v2.5 Bengali; alternative candidate: `Dhruva`). **Status: [UNVERIFIED - pending live listen]**.
  - English: `Kaveri` (Source: `docs.gnani.ai/timbre-voice-engine/voices` - Timbre v2.5 English). *Note: Previously guessed 'Clara' was unverified and has been replaced with documented 'Kaveri'*. **Status: [UNVERIFIED - pending live listen]**.
- **Speech & Pronunciation Behavior (UNVERIFIED - MOCK RUN ONLY)**:
  - Pronunciation of Roman code-mixed Hinglish and Benglish by `Poorvi` and `Kirra`: **[UNVERIFIED - requires live human listening test]**.
  - Script output format for code-mixed speech under `indic-auto` vs fixed codes: **[UNVERIFIED - requires live STT on real clips]**.
- **TTS Cache**: SHA-256 hash of `text|lang|voice|model` persisted in SQLite/Postgres `audio_cache` table. Cache hits bypass network and record 0 units/0 credits in `gnani_usage`. Cache eviction purges oldest entries when exceeding `TTS_CACHE_MAX_MB` (default 200MB).
- **Credit Guards**: Guard enforced in `check_budget_guard()`. Blocks outbound live calls with `GnaniBudgetExceededError` if:
  1. `total_spent + planned > GNANI_CREDIT_BUDGET_TOTAL` (5,000 credits).
  2. `remaining < GNANI_CREDIT_RESERVE` (500 reserve credits).
  3. `today_spent + planned > GNANI_DAILY_CREDIT_CAP` (if daily cap configured).
- **Environment Findings**:
  - Windows Python requires `tzdata` package for `zoneinfo.ZoneInfo("Asia/Kolkata")` database mapping, with `UTC+05:30` fallback.
  - Windows CLI requires UTF-8 stdout reconfiguration (`sys.stdout.reconfigure(encoding="utf-8")`) for printing Hindi and Bengali Unicode scripts safely.

## To verify (Agent Builder)
- Is Dynamic Messages enabled for our bot? (needs Gnani)
- Languages supported by agents (Get Languages) and LLM models available (Get LLM Models); is Evon among them?
- Credit cost per agent call minute.
- Does the post-call webhook include NO ANSWER status and clientReferenceId?
- Max wait for the initial-message API (docs say 10 s) and observed latency.
- Can On-Call action responses feed the agent speech reliably (Stage C)?
- Dashboard "Import an Agent" JSON schema: undocumented. Get it by creating one agent and calling GET /v1/agents/{botId}.
- Are language codes hi-IN, bn-IN, en-IN accepted for agents? (Get Languages)
- Do scenario-based agents expose different JSON from prompt-based ones?

## Phase 1 Golden Eval Findings (6 Failing Expanded Cases)
The Phase 1 golden parser achieved 100% on all seed cases, 100% on the 9 real spike transcripts, and 91.0% (61/67) on the expanded dataset. The 6 failing cases and the root cause for each:
1. `char pastry pack kar do`: Quantity became 2 instead of 4 because the trailing imperative verb particle "do" ("kar do") collided with number lexicon "do" = 2.
2. `5 pastry chocolate flavour`: Extracted item as "Chocolate Cake" instead of "Pastry" with variant "chocolate" because "chocolate" matched the alias of "Chocolate Cake" before item "Pastry" could claim it as a flavour.
3. `dhai sau gram chocolate pastry`: Extracted item as "Chocolate Cake" instead of "Pastry" with weight 250g because "chocolate" greedily bound to "Chocolate Cake".
4. `bees roti deliver kar do`: Quantity became 2 instead of 20 because the trailing verb "kar do" collided with number "do" = 2.
5. `four pastries chocolate flavour`: Extracted item as "Chocolate Cake" instead of "Pastry" with variant "chocolate" due to greedy "chocolate" item alias binding.
6. `pickup tomorrow at 5 pm`: Mode was classified as "delivery" instead of "pickup" because fulfillment mode detection prioritized the delivery regex pattern.

