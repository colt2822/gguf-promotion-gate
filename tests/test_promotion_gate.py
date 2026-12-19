from __future__ import annotations

import json
from pathlib import Path

from gguf_promotion_gate import (
    compare_reports,
    load_thresholds,
    mcnemar_exact,
    render_markdown_report,
    sha256_file,
    verify_sha256,
)
from gguf_promotion_gate.cli import main as cli_main


def test_promote_ready_and_hold(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    cfg = load_thresholds(repo_root / "examples" / "thresholds.toml")
    champ = json.loads((repo_root / "examples" / "champion.json").read_text(encoding="utf-8"))
    cand_pass = json.loads((repo_root / "examples" / "candidate_pass.json").read_text(encoding="utf-8"))
    cand_hold = json.loads((repo_root / "examples" / "candidate_hold.json").read_text(encoding="utf-8"))

    res_pass = compare_reports(cand_pass, champ, cfg)
    assert res_pass["decision"] == "PROMOTE READY"
    assert all(res_pass["checks"].values())
    assert "PROMOTE READY" in render_markdown_report(res_pass)

    res_hold = compare_reports(cand_hold, champ, cfg)
    assert res_hold["decision"] == "HOLD"
    assert res_hold["checks"]["hallucination_ceiling"] is False
    assert res_hold["checks"]["holdout_floor"] is False


def test_mcnemar_exact() -> None:
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(6, 0) < 0.05


def test_sha256_and_cli_dry_run(tmp_path: Path, capsys) -> None:
    artifact = tmp_path / "model.gguf"
    artifact.write_bytes(b"synthetic-gguf-bytes")
    digest = sha256_file(artifact)
    assert verify_sha256(artifact, digest)

    repo_root = Path(__file__).resolve().parents[1]
    out_json = tmp_path / "decision.json"
    rc = cli_main([
        "evaluate",
        "--candidate", str(repo_root / "examples" / "candidate_pass.json"),
        "--champion", str(repo_root / "examples" / "champion.json"),
        "--config", str(repo_root / "examples" / "thresholds.toml"),
        "--candidate-gguf", str(artifact),
        "--expected-sha256", digest,
        "--out-json", str(out_json),
        "--dry-run",
    ])
    assert rc == 0
    assert not out_json.exists()
    out = json.loads(capsys.readouterr().out)
    assert out["decision"] == "PROMOTE READY"
