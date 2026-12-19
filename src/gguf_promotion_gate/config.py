"""Threshold configuration loading (TOML / JSON) for gguf-promotion-gate."""
from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class GateThresholds:
    """Configurable promotion gate thresholds."""

    min_holdout_floor: int = 1
    max_hallucination_rate: float = 0.0
    max_mcnemar_p: float = 0.05
    require_strict_win: bool = True
    require_key_non_regression: bool = True
    hallucination_bucket: str = "contradictory_missing"


def load_thresholds(path: str | Path) -> GateThresholds:
    """Load GateThresholds from a .toml or .json file."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".toml":
        data: dict[str, Any] = tomllib.loads(p.read_text(encoding="utf-8"))
        if "thresholds" in data and isinstance(data["thresholds"], dict):
            data = data["thresholds"]
    elif suffix == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
    else:
        raise ValueError(f"Unsupported config format: {p.suffix}")

    return GateThresholds(
        min_holdout_floor=int(data.get("min_holdout_floor", 1)),
        max_hallucination_rate=float(data.get("max_hallucination_rate", 0.0)),
        max_mcnemar_p=float(data.get("max_mcnemar_p", 0.05)),
        require_strict_win=bool(data.get("require_strict_win", True)),
        require_key_non_regression=bool(data.get("require_key_non_regression", True)),
        hallucination_bucket=str(data.get("hallucination_bucket", "contradictory_missing")),
    )
