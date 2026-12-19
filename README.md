# gguf-promotion-gate

[![CI](https://github.com/colt2822/gguf-promotion-gate/actions/workflows/ci.yml/badge.svg)](https://github.com/colt2822/gguf-promotion-gate/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)

Model-agnostic GGUF promotion gate with exact McNemar significance testing, holdout floors, and SHA-256 verification.

## Why this exists

Promoting a quantized or fine-tuned GGUF model based on average benchmark score alone risks silent regressions on holdout splits, elevated hallucination rates on contradictory inputs, or statistically insignificant gains. `gguf-promotion-gate` pairs candidate and champion evaluation reports, runs exact two-sided McNemar significance testing on discordant cases, enforces configurable holdout and hallucination bounds, and optionally verifies the target GGUF artifact's SHA-256 digest before emitting a `PROMOTE READY` or `HOLD` decision.

## Architecture

```text
candidate.json + champion.json + thresholds.toml
                     │
                     ▼
        ┌─────────────────────────┐
        │   gguf-promotion-gate   │
        │  - Exact McNemar test   │
        │  - Holdout floor check  │
        │  - Hallucination cap    │
        │  - Optional SHA-256     │
        └────────────┬────────────┘
                     │
       ┌─────────────┴─────────────┐
       ▼                           ▼
PROMOTE READY (exit 0)        HOLD (exit 1)
```

- **Thresholds (`config.py`)**: Loads `min_holdout_floor`, `max_hallucination_rate`, `max_mcnemar_p`, and regression flags from TOML or JSON.
- **Gate (`gate.py`)**: Runs exact two-sided McNemar significance testing on paired discordant cases, enforces holdout floor and hallucination ceiling, verifies artifact SHA-256 digests, and renders JSON + Markdown reports.
- **CLI (`cli.py`)**: Safe by default—never restarts live services; `--dry-run` emits decisions without writing files.

## 60-Second Quickstart

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
gguf-promotion-gate evaluate \
  --candidate examples/candidate_pass.json \
  --champion examples/champion.json \
  --config examples/thresholds.toml \
  --dry-run
```

Sample output:

```json
{
  "decision": "PROMOTE READY",
  "candidate": {
    "strict_accuracy": 1.0,
    "key_accuracy": 1.0,
    "hallucinations": 0,
    "hallucination_rate": 0.0,
    "holdout_strict": 5,
    "holdout_total": 5
  },
  "champion": {
    "strict_accuracy": 0.25,
    "key_accuracy": 0.5875,
    "hallucinations": 0,
    "hallucination_rate": 0.0,
    "holdout_strict": 4,
    "holdout_total": 5
  },
  "wins": 6,
  "losses": 0,
  "mcnemar_p": 0.03125,
  "checks": {
    "strict_win": true,
    "key_non_regression": true,
    "hallucination_ceiling": true,
    "holdout_floor": true,
    "mcnemar_significant": true
  }
}
```

Licensed under Apache-2.0.
