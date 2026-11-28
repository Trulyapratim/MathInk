#!/usr/bin/env python3
"""Compile a saved flat Gemini JSON response into a validated MathInk plan.

This command does not call Gemini. It is useful after a generation response was
saved but local compilation failed, allowing parser/validator fixes to be
applied without spending another API request.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv
from generate_mathink_plan import load_bundle, validate_and_normalize_draft

ROOT = Path(__file__).resolve().parent


def main() -> int:
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path, help="analysis_bundle.json used for generation")
    parser.add_argument("--raw", required=True, type=Path, help="Saved Gemini flat JSON response")
    parser.add_argument("--output", required=True, type=Path, help="Destination for validated MathInk plan")
    parser.add_argument("--model", default=None, help="Model name to record in review metadata")
    args = parser.parse_args()

    bundle = load_bundle(args.bundle.expanduser().resolve())
    raw_path = args.raw.expanduser().resolve()
    output_path = args.output.expanduser().resolve()
    try:
        draft = json.loads(raw_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot read saved Gemini response {raw_path}: {exc}") from exc

    plan = validate_and_normalize_draft(draft, bundle, model_name=args.model)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    validator = ROOT / "validate_math_ink_plan.py"
    subprocess.run([sys.executable, str(validator), str(output_path)], cwd=ROOT, check=True)
    print(f"DRAFT PLAN COMPILED OFFLINE: {output_path}")
    print(f"  Source response: {raw_path}")
    print(f"  Events: {len(plan['events'])}")
    print("  Gemini API calls made: 0")
    print("  Review status: REQUIRED before rendering")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError) as exc:
        print(f"OFFLINE PLAN COMPILATION FAILED: {exc}", file=sys.stderr)
        raise SystemExit(2)
