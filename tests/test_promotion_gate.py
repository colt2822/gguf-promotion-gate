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


def test_zero_discordant_pairs_holds() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    cfg = load_thresholds(repo_root / "examples" / "thresholds.toml")
    champ = json.loads((repo_root / "examples" / "champion.json").read_text(encoding="utf-8"))
    res = compare_reports(champ, champ, cfg)
    assert res["mcnemar_p"] == 1.0
    assert res["decision"] == "HOLD"


def test_sha256_mismatch_and_reject_exit_code(tmp_path: Path, capsys) -> None:
    artifact = tmp_path / "model.gguf"
    artifact.write_bytes(b"synthetic-gguf-bytes")
    bad_digest = "0" * 64

    rc_hash = cli_main(["hash", str(artifact), "--expected", bad_digest])
    assert rc_hash == 1
    hash_out = json.loads(capsys.readouterr().out)
    assert hash_out["verified"] is False

    repo_root = Path(__file__).resolve().parents[1]
    rc_eval = cli_main([
        "evaluate",
        "--candidate", str(repo_root / "examples" / "candidate_pass.json"),
        "--champion", str(repo_root / "examples" / "champion.json"),
        "--config", str(repo_root / "examples" / "thresholds.toml"),
        "--candidate-gguf", str(artifact),
        "--expected-sha256", bad_digest,
        "--dry-run",
    ])
    assert rc_eval == 1
    eval_out = json.loads(capsys.readouterr().out)
    assert eval_out["decision"] == "HOLD"
    assert eval_out["checks"]["artifact_sha256"] is False


def test_holdout_floor_and_hallucination_ceiling_breaches() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    cfg = load_thresholds(repo_root / "examples" / "thresholds.toml")
    champ = json.loads((repo_root / "examples" / "champion.json").read_text(encoding="utf-8"))
    cand_pass = json.loads((repo_root / "examples" / "candidate_pass.json").read_text(encoding="utf-8"))

    low_holdout = dict(
        cand_pass,
        holdout=[{**item, "strict": False} for item in cand_pass["holdout"]],
    )
    res_floor = compare_reports(low_holdout, champ, cfg)
    assert res_floor["checks"]["holdout_floor"] is False
    assert res_floor["decision"] == "HOLD"

    high_halluc = dict(
        cand_pass,
        adversarial=[
            {**item, "halluc": True} if item.get("bucket") == "contradictory_missing" else item
            for item in cand_pass["adversarial"]
        ],
    )
    res_halluc = compare_reports(high_halluc, champ, cfg)
    assert res_halluc["checks"]["hallucination_ceiling"] is False
    assert res_halluc["decision"] == "HOLD"


def test_cli_version_and_missing_file_errors(tmp_path: Path, capsys) -> None:
    import pytest

    with pytest.raises(SystemExit) as exc_info:
        cli_main(["--version"])
    assert exc_info.value.code == 0
    assert "gguf-promotion-gate" in capsys.readouterr().out

    missing = tmp_path / "does-not-exist.json"
    rc = cli_main(["evaluate", "--candidate", str(missing), "--champion", str(missing)])
    assert rc == 2
    assert "error:" in capsys.readouterr().err
