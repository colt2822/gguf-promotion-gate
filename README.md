# gguf-promotion-gate

Model-agnostic GGUF promotion gate comparing a candidate evaluation report against an active champion. Python 3.10+, zero runtime dependencies.

## Problem

Promoting a quantized or fine-tuned GGUF model based on average score alone risks silent regressions on holdout splits, elevated hallucination rates on contradictory inputs, or statistically insignificant gains.

## Architecture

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
  "wins": 6,
  "losses": 0,
  "mcnemar_p": 0.03125
}
```

Licensed under Apache-2.0.
