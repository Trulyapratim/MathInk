#!/usr/bin/env python3
"""Deprecated legacy planner from the pre-MathInk renderer.

The old planner emits an incompatible annotation format and used OpenAI. The
current M2 flow is generate_mathink_plan.py with Google Gemini.
"""

def main() -> int:
    raise SystemExit(
        "This is a legacy pre-MathInk planner and is no longer supported.\n"
        "Use prepare_lesson.py followed by generate_mathink_plan.py (Gemini)."
    )


if __name__ == "__main__":
    main()
