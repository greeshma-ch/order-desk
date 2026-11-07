# Parallel sessions: ownership, worktrees, merge protocol

Three sessions at most. Each has ONE owner folder set. Nobody edits another session's folders.

| Session | Tool | Branch / folder | Owns | Must not touch |
|---|---|---|---|---|
| A backend | Antigravity | `main`, repo root | backend/, lexicon/, alembic migrations, docs/GNANI_NOTES.md, docs/openapi.json | frontend/, eval/ |
| B frontend | Claude Code | `track/frontend`, worktree ..\od-frontend | frontend/ | everything else |
| C eval + small tasks | Claude Code | `track/eval`, worktree ..\od-eval | eval/, scripts/ (not spike_languages.py), CI and deploy config files (new files), README | backend/, frontend/, lexicon/ |

Shared files (AGENTS.md, CLAUDE.md, docs/SPEC.md, docs/PHASES.md, docs/MANUAL_TESTS.md, Makefile, make.cmd, requirements, .env.example): only the human edits these. If a session needs a change, it writes the request into docs/OPEN_QUESTIONS.md.

## Setup (PowerShell, from the main repo folder; commit everything first)
```
git add -A; git commit -m "chore: checkpoint before parallel sessions"
git worktree add ..\od-frontend -b track/frontend
git worktree add ..\od-eval -b track/eval
```
Worktrees do not contain `.env` (untracked), so sessions B and C have no Gnani key. That is intended. Frontend: `cd ..\od-frontend\frontend; npm install`. Eval: create a venv in ..\od-eval and install the backend requirements.

## Contracts so tracks do not block each other
- Backend exports `docs/openapi.json` after every API change (script: scripts/export_openapi.py, owned by A).
- Frontend generates its typed client from that file, and develops against a mock server (MSW) until the real API exists. SPEC section 12 is the starting contract.
- Eval imports backend parsers read-only once merged to main; until then it uses stubs with the same function signatures from SPEC.

## Safety rules for auto mode (all sessions)
- `.claude/settings.json` denies reading `.env`, pushing, hard resets, recursive deletes, live tests and trigger calls. Verify the syntax in the Claude Code docs for your version; test it by asking the session to read `.env` (it must be refused).
- Live Gnani calls run ONLY when the human sets `ALLOW_LIVE=1` in that terminal for one command. Live tests must skip otherwise. No session has the key except A's folder, and A must never run live tests on its own.
- Agent calls (20 credits) and WhatsApp sends to real numbers: human only.
- Auto mode never approves: new dependencies without a one-line reason, deleting tests, editing shared files, network calls to unknown hosts.

## Merge protocol
1. A commits to main after `make check` is green.
2. B and C: `git rebase main` at least once a day.
3. When a track passes its gate: human runs `make check` in that worktree, then in the main folder `git merge --no-ff track/frontend` (or track/eval), re-runs `make check`, then `git branch` stays for the next round.
4. Conflicts: the human resolves; never let an agent force-resolve.

## Session startup prompts

### A: Antigravity (backend)
```
You are Track A (backend). Read AGENTS.md, docs/SPEC.md, docs/PARALLEL_SESSIONS.md and docs/PHASES.md (Phase 1 then Phase 2). You own backend/, lexicon/, migrations, docs/GNANI_NOTES.md and docs/openapi.json. Do not touch frontend/ or eval/. Work on main, small commits, make check green before each commit. Export docs/openapi.json after any API change. Never run live tests or live Gnani calls unless I set ALLOW_LIVE=1. Stop at each phase gate and print a GATE REPORT. Ask for human review of every Bengali/Hindi lexicon change.
```

### B: Claude Code (frontend), run from ..\od-frontend
```
You are Track B (frontend). Read AGENTS.md, docs/SPEC.md sections 12-13, docs/PARALLEL_SESSIONS.md. You own frontend/ only. Build the owner panel and customer tracker (React, Vite, TS, Tailwind, shadcn/ui, Motion) against a typed mock API (MSW) that mirrors SPEC section 12; switch to docs/openapi.json types when it exists. No API keys, no live backend until told. Warm high-contrast design, Noto Sans Bengali/Devanagari, reduced motion, small bundle, label simulated calls as simulated. Run make check and npm run e2e before reporting. Plan first, then wait for my approval.
```

### C: Claude Code (eval and small tasks), run from ..\od-eval
```
You are Track C (eval and small tasks). Read AGENTS.md, docs/SPEC.md section 15 and 17, docs/PARALLEL_SESSIONS.md. You own eval/, scripts/ (except spike_languages.py), CI and deploy config files, and the README. Build the eval pipeline with mocked Gnani only: generators per language, phone-band (8 kHz band-pass) and noise degradation at clean/20/10/5 dB SNR, WER/CER (jiwer) and field-accuracy scoring, results as JSON for /api/eval/latest, throttle to 50 requests per minute with 429 backoff. No live Gnani calls. Do not edit backend/ or lexicon/. Plan first, then wait for my approval.
```
