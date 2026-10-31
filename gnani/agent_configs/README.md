# Gnani agent configs (JSON)

The dashboard "Import an Agent" box takes a .json file in Gnani's own export format. That schema is NOT documented, so do not guess it. Two safe routes:

## Route A: API (documented fields only)
Needs a Platform API key with the `agents` permission (Agent Builder > Settings > API Keys). Host: https://api.inya.ai/platform, header `x-api-key` (not the speech-API key).
1. `curl -X POST "https://api.inya.ai/platform/v1/agents" -H "x-api-key: $GNANI_AGENTS_API_KEY" -H "Content-Type: application/json" -d @01_create_agent.json`  -> copy `response.botId`.
2. Check the language codes first: `GET /v1/agents/config/languages` and `GET /v1/agents/config/transcriber_config?language=hi-IN` (and tts_config). Edit `botDetails.language` in 02 if the codes differ. Docs say up to three languages per agent.
3. Optional: `POST /v1/agents/prompt/validate` with {"systemPrompt": "..."} to check the Jinja2 variables.
4. `curl -X PUT "https://api.inya.ai/platform/v1/agents/$BOT_ID" -H "x-api-key: $GNANI_AGENTS_API_KEY" -H "Content-Type: application/json" -d @02_update_agent.json`
5. Set the post-call webhook with 03 (edit URL and secret) using the same PUT.
6. Test call (whitelisted number only): `curl -X POST "https://api.inya.ai/platform/v1/agents/$BOT_ID/trigger_call?environment=development" -H "x-api-key: $GNANI_AGENTS_API_KEY" -H "Content-Type: application/json" -d @04_trigger_call.json`  (edit the phone number to your own whitelisted one; never commit it).
Voice, LLM and pre-call variable settings are also set via Update Agent: read that docs page and `GET /v1/agents/config/tts_config`, `llm_models` before adding them.

## Route B: dashboard (fastest, no JSON)
Create a Single Prompt agent, paste `systemPrompt` and the greeting from 02 into the editor, pick the voice and language in the UI. To obtain the real import/export schema, create one agent in the UI, then `GET /v1/agents/$BOT_ID` and use that output as your template.

## Notes
- Variables use {{ name }}; Dynamic Messages must be enabled by Gnani for per-call greetings.
- These files are for prompt-based agents. Scenario-based agents may use a different structure: check with Get Agent after creating one.
- Phone numbers here are placeholders. Use only numbers whose owners verified them in the dashboard.
