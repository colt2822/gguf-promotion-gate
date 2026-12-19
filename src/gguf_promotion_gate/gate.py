"""Promotion gate comparison, McNemar exact test, SHA-256 verification, and Markdown reporting."""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any

from .config import GateThresholds


def mcnemar_exact(wins: int, losses: int) -> float:
    """Exact two-sided conditional binomial test on discordant pairs."""
    n = wins + losses
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(wins, losses) + 1))
    return min(1.0, 2 * tail / (1 << n))


def sha256_file(path: str | Path) -> str:
    """Compute hex SHA-256 digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def verify_sha256(path: str | Path, expected_hex: str) -> bool:
    """Verify a file's SHA-256 digest against `expected_hex`."""
    return sha256_file(path).lower() == expected_hex.strip().lower()


def index_split(data: dict[str, Any], split: str) -> dict[Any, dict[str, Any]]:
    """Validate and index an evaluation split ('adversarial' or 'holdout')."""
    if split not in data or not isinstance(data[split], list) or not data[split]:
        raise ValueError(f"missing or empty split: {split}")
    indexed: dict[Any, dict[str, Any]] = {}
    for row in data[split]:
        ident = row.get("id")
        if type(ident) not in (str, int) or ident in indexed or type(row.get("strict")) is not bool:
            raise ValueError(f"invalid or duplicate row in {split}")
        if split == "adversarial":
            key = row.get("key")
            if (
                type(key) not in (int, float)
                or not 0 <= key <= 1
                or type(row.get("halluc")) is not bool
                or not isinstance(row.get("bucket"), str)
            ):
                raise ValueError("invalid adversarial score")
        indexed[ident] = row
    return indexed


def compare_reports(
    candidate: dict[str, Any],
    champion: dict[str, Any],
    thresholds: GateThresholds | None = None,
) -> dict[str, Any]:
    """Compare candidate vs. champion evaluation reports and return PROMOTE READY or HOLD."""
    cfg = thresholds or GateThresholds()
    a = index_split(candidate, "adversarial")
    b = index_split(champion, "adversarial")
    h = index_split(candidate, "holdout")
    k = index_split(champion, "holdout")

    if a.keys() != b.keys() or h.keys() != k.keys() or any(a[i]["bucket"] != b[i]["bucket"] for i in a):
        raise ValueError("unpaired evaluation splits")

    bucket_ids = [i for i in a if a[i]["bucket"] == cfg.hallucination_bucket]
    n_adv = len(a)

    def _metrics(rows: dict[Any, dict[str, Any]], held: dict[Any, dict[str, Any]]) -> dict[str, Any]:
        halluc_count = sum(rows[i]["halluc"] for i in bucket_ids)
        halluc_rate = (halluc_count / len(bucket_ids)) if bucket_ids else 0.0
        return {
            "strict_accuracy": round(sum(r["strict"] for r in rows.values()) / n_adv, 6),
            "key_accuracy": round(math.fsum(r["key"] for r in rows.values()) / n_adv, 6),
            "hallucinations": halluc_count,
            "hallucination_rate": round(halluc_rate, 6),
            "holdout_strict": sum(r["strict"] for r in held.values()),
            "holdout_total": len(held),
        }

    cand_m = _metrics(a, h)
    champ_m = _metrics(b, k)

    wins = sum(a[i]["strict"] and not b[i]["strict"] for i in a)
    losses = sum(b[i]["strict"] and not a[i]["strict"] for i in a)
    p_val = mcnemar_exact(wins, losses)

    checks = {
        "strict_win": (wins > losses) if cfg.require_strict_win else (wins >= losses),
        "key_non_regression": (
            cand_m["key_accuracy"] >= champ_m["key_accuracy"] if cfg.require_key_non_regression else True
        ),
        "hallucination_ceiling": cand_m["hallucination_rate"] <= cfg.max_hallucination_rate,
        "holdout_floor": cand_m["holdout_strict"] >= max(cfg.min_holdout_floor, champ_m["holdout_strict"]),
        "mcnemar_significant": p_val < cfg.max_mcnemar_p,
    }
    decision = "PROMOTE READY" if all(checks.values()) else "HOLD"
    return {
        "decision": decision,
        "candidate": cand_m,
        "champion": champ_m,
        "wins": wins,
        "losses": losses,
        "mcnemar_p": round(p_val, 8),
        "checks": checks,
    }


def render_markdown_report(summary: dict[str, Any]) -> str:
    """Render a concise Markdown promotion report."""
    lines = [
        f"# GGUF Promotion Gate: {summary['decision']}",
        "",
        f"- **McNemar p-value:** {summary.get('mcnemar_p')}",
        f"- **Discordant pairs (wins / losses):** {summary.get('wins')} / {summary.get('losses')}",
        "",
        "## Checks",
    ]
    for name, passed in summary.get("checks", {}).items():
        lines.append(f"- `{name}`: {'PASS' if passed else 'FAIL'}")

    cand = summary.get("candidate", {})
    champ = summary.get("champion", {})
    lines.extend([
        "",
        "## Metrics",
        "| Metric | Candidate | Champion |",
        "| --- | ---: | ---: |",
        f"| Strict Accuracy | {cand.get('strict_accuracy')} | {champ.get('strict_accuracy')} |",
        f"| Key Accuracy | {cand.get('key_accuracy')} | {champ.get('key_accuracy')} |",
        f"| Hallucination Rate | {cand.get('hallucination_rate')} | {champ.get('hallucination_rate')} |",
        f"| Holdout Strict | {cand.get('holdout_strict')}/{cand.get('holdout_total')} | {champ.get('holdout_strict')}/{champ.get('holdout_total')} |",
    ])
    return "\n".join(lines) + "\n"
