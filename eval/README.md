# Order Desk Evaluation Harness

Offline evaluation pipeline for STT + parser accuracy across 5 languages
and 4 SNR levels. All Gnani calls are mocked.

## Quick Start

```bash
# From repo root
cd eval
python -m eval --help

# Dry run (credit estimate only)
python -m eval --dry-run

# Full test eval (mock Gnani)
python -m eval --split test --max-credits 50

# Run specific languages
python -m eval --languages en hi --snr clean 10
```

## Architecture

### Three Stages

1. **Synthesize**: Generate synthetic orders/commands → TTS (Timbre) → cache by hash
2. **Degrade**: Apply phone-band (8kHz, 300-3400Hz) + noise at clean/20/10/5 dB SNR
3. **Score**: STT (Prisma) → parse → WER/CER + field/intent accuracy

### Credit Budgeting

- TTS cached by `sha256(text|lang|voice|model)` - synthesized once per unique text
- Degradation is local (free)
- STT runs on all degraded versions
- Pre-flight estimate printed before each stage
- Hard cap enforced via `max_credits_per_run`

### Rate Limiting

- Token bucket: 50 req/min STT, 50 req/min TTS (margin under Gnani's 60)
- 429 retry with exponential backoff + jitter
- Shared with backend stubs for consistent behavior

## Output

Results written to `eval/results/latest.json` with schema at `eval/schema/eval_latest.schema.json`.

Session A serves this via `/api/eval/latest`. Track B builds the accuracy page.

### Key Metrics

| Metric | Scope |
|--------|-------|
| WER / CER | Per language × SNR |
| Field accuracy | item, variant, qty/weight, date, time, mode, address, message, modifiers |
| Exact order accuracy | All fields correct |
| Owner intent accuracy | ACCEPT/REJECT/UNAVAILABLE/READY/OUT_FOR_DELIVERY/READY_AND_DISPATCH/DELAY/RELAY/LIST/SUMMARY |
| Entity accuracy | order_ref, item, ready_at, eta_minutes, rider_name, minutes, free_text |

## Testing

```bash
# Unit tests
pytest eval/tests/unit -v

# Integration tests (mock Gnani)
pytest eval/tests/integration -v

# All tests
pytest eval/tests -v
```

## Configuration

Edit `eval/config.py` or use CLI args:
- `languages`: en, hi, bn, hinglish, benglish
- `snr_levels`: clean, 20, 10, 5
- `voices`: Kaveri (en), Poorvi (hi/hinglish), Kirra (bn/benglish)
- `orders_per_lang_per_config`: default 15
- `owner_commands_per_lang_per_config`: default 15

## Dependencies

- Python 3.11+
- ffmpeg (system binary) for phone-band degradation
- numpy, scipy, jiwer, pyyaml, pytest, pytest-asyncio