@AGENTS.md

## Claude Code specifics
- Start each phase in plan mode: read docs/SPEC.md and the current section of docs/PHASES.md, present a short plan, wait for approval, then execute.
- `/clear` between phases. At the start of each phase re-read AGENTS.md and the phase section.
- Delegate with the sub-agents in `.claude/agents/`: speech-ai-engineer (Gnani, lexicon, parsers, eval), backend-engineer (FastAPI, DB, state machine, channels), frontend-engineer (both panels), devops-engineer (deploy, CI, scheduler), qa-engineer (writes and runs the gate tests), reviewer (checks the diff against the spec before the gate).
- Before reporting a gate, ask `reviewer` to check the diff against docs/SPEC.md and the hard rules.
- Run commands yourself and show real output. Do not summarise from memory.
- Keep answers short. Show diffs and test output, not essays.
