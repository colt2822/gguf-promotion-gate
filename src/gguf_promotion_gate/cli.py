"""CLI entrypoint for gguf-promotion-gate."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import GateThresholds, load_thresholds
from .gate import compare_reports, render_markdown_report, sha256_file, verify_sha256


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="gguf-promotion-gate",
        description="Model-agnostic GGUF promotion gate (PROMOTE READY vs. HOLD).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_eval = sub.add_parser("evaluate", help="Compare candidate report against champion.")
    p_eval.add_argument("--candidate", type=Path, required=True)
    p_eval.add_argument("--champion", type=Path, required=True)
    p_eval.add_argument("--config", type=Path, default=None)
    p_eval.add_argument("--out-json", type=Path, default=None)
    p_eval.add_argument("--out-md", type=Path, default=None)
    p_eval.add_argument("--candidate-gguf", type=Path, default=None)
    p_eval.add_argument("--expected-sha256", default=None)
    p_eval.add_argument("--dry-run", action="store_true", help="Do not write output files.")

    p_hash = sub.add_parser("hash", help="Compute or verify SHA-256 of a GGUF artifact.")
    p_hash.add_argument("file", type=Path)
    p_hash.add_argument("--expected", default=None)

    args = parser.parse_args(argv)

    if args.cmd == "hash":
        try:
            digest = sha256_file(args.file)
        except OSError as exc:
            print(f"error: cannot read artifact '{args.file}': {exc}", file=sys.stderr)
            return 2
        ok = True if args.expected is None else verify_sha256(args.file, args.expected)
        print(json.dumps({"file": str(args.file), "sha256": digest, "verified": ok}, indent=2))
        return 0 if ok else 1

    try:
        thresholds = load_thresholds(args.config) if args.config else GateThresholds()
    except (OSError, ValueError) as exc:
        print(f"error: failed to load config '{args.config}': {exc}", file=sys.stderr)
        return 2

    try:
        cand_data = json.loads(args.candidate.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: failed to load candidate report '{args.candidate}': {exc}", file=sys.stderr)
        return 2

    try:
        champ_data = json.loads(args.champion.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: failed to load champion report '{args.champion}': {exc}", file=sys.stderr)
        return 2

    if not isinstance(cand_data, dict) or not isinstance(champ_data, dict):
        print("error: candidate and champion reports must be JSON objects", file=sys.stderr)
        return 2

    summary = compare_reports(cand_data, champ_data, thresholds)

    if args.candidate_gguf and args.expected_sha256:
        try:
            sha_ok = verify_sha256(args.candidate_gguf, args.expected_sha256)
        except OSError as exc:
            print(f"error: cannot read GGUF artifact '{args.candidate_gguf}': {exc}", file=sys.stderr)
            return 2
        summary["checks"]["artifact_sha256"] = sha_ok
        if not sha_ok:
            summary["decision"] = "HOLD"

    if not args.dry_run:
        if args.out_json:
            args.out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        if args.out_md:
            args.out_md.write_text(render_markdown_report(summary), encoding="utf-8")

    print(json.dumps(summary, indent=2))
    return 0 if summary["decision"] == "PROMOTE READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
