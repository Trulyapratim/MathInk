#!/usr/bin/env python3
"""Run MathInk's structural, timing and advisory quality checks."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from generate_mathink_plan import (
    load_bundle,
    validate_transcript_alignment,
)
from teaching_coverage_audit import audit_teaching_coverage
from semantic_alignment_audit import audit_semantic_alignment

ROOT = Path(__file__).resolve().parent


def build_quality_report(
    bundle: dict[str, Any],
    plan: dict[str, Any],
) -> dict[str, Any]:
    events = plan.get("events")

    if not isinstance(events, list) or not events:
        raise ValueError("Plan contains no annotation events")

    # Independent transcript and word-timing verification.
    for event in events:
        validate_transcript_alignment(bundle["audio"], event)

    coverage = audit_teaching_coverage(bundle, plan)
    numeric = audit_semantic_alignment(bundle, plan)

    return {
        "overall_status": "checks_passed_teacher_review_required",
        "structural_validation": "passed",
        "transcript_alignment": {
            "status": "passed",
            "events_checked": len(events),
        },
        "teaching_coverage": coverage,
        "numeric_evidence": numeric,
        "teacher_review_required": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    try:
        bundle = load_bundle(args.bundle.expanduser().resolve())
        plan_path = args.plan.expanduser().resolve()
        output_path = args.output.expanduser().resolve()

        plan = json.loads(plan_path.read_text(encoding="utf-8"))

        # Run the existing structural MathInk validator first.
        validator = ROOT / "validate_math_ink_plan.py"
        result = subprocess.run(
            [sys.executable, str(validator), str(plan_path)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )

        if result.stdout:
            print(result.stdout, end="")

        if result.returncode != 0:
            if result.stderr:
                print(result.stderr, file=sys.stderr, end="")
            print("QUALITY CHECK FAILED: structural validation.")
            return result.returncode

        report = build_quality_report(bundle, plan)

    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"QUALITY CHECK FAILED: {exc}", file=sys.stderr)
        return 2

    coverage = report["teaching_coverage"]
    numeric = report["numeric_evidence"]

    report["source_plan"] = str(plan_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("\nMATHINK UNIFIED QUALITY CHECK")
    print("=" * 48)
    print("Structural validation: PASSED")
    print("Transcript alignment: PASSED")
    print("Events checked:", len(plan["events"]))
    print(
        "Potentially uncovered narration:",
        len(coverage["uncovered_spans"]), "spans"
    )
    print(
        "Unavailable numeric evidence:",
        len(numeric["findings"]), "events"
    )
    print("\nTeacher review: REQUIRED")
    print("Final status: CHECKS PASSED; REVIEW REQUIRED")
    print("Report saved:", output_path)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
