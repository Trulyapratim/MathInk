#!/usr/bin/env python3
"""Input-driven MathInk command-line runner.

M1 removes hardcoded media paths. It accepts explicit image/audio/plan/output
paths, validates that the reviewed plan is compatible with the media, then
renders using the existing MathInk engine. It does not invent a new plan for
an arbitrary lesson; automatic planning is a later milestone.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DURATION_TOLERANCE_SECONDS = 0.25


class InputValidationError(ValueError):
    """Raised when supplied media and the annotation plan are incompatible."""


def _resolve_file(value: str | Path, label: str) -> Path:
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise InputValidationError(f"{label} file does not exist: {path}")
    return path


def _probe_audio_duration(audio_path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe was not found. Install FFmpeg (macOS: brew install ffmpeg).")
    result = subprocess.run(
        [
            ffprobe, "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        duration = float(result.stdout.strip())
    except (TypeError, ValueError) as exc:
        raise RuntimeError(f"Could not read audio duration from {audio_path}") from exc
    if duration <= 0:
        raise InputValidationError(f"Audio duration must be positive; got {duration}")
    return duration


def validate_inputs(
    image_path: str | Path,
    audio_path: str | Path,
    plan_path: str | Path,
    duration_tolerance: float = DEFAULT_DURATION_TOLERANCE_SECONDS,
) -> dict[str, Any]:
    """Validate paths, image geometry and plan/audio duration compatibility."""
    image = _resolve_file(image_path, "Background image")
    audio = _resolve_file(audio_path, "Teacher audio")
    plan_file = _resolve_file(plan_path, "Annotation plan")

    try:
        plan = json.loads(plan_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InputValidationError(f"Annotation plan is not valid JSON: {plan_file}: {exc}") from exc

    canvas = plan.get("canvas", {})
    try:
        canvas_width = int(canvas["width"])
        canvas_height = int(canvas["height"])
        planned_duration = float(plan["audio"]["duration_seconds"])
    except (KeyError, TypeError, ValueError) as exc:
        raise InputValidationError(
            "Plan must define canvas.width, canvas.height and audio.duration_seconds"
        ) from exc

    if canvas_width <= 0 or canvas_height <= 0 or planned_duration <= 0:
        raise InputValidationError("Plan canvas dimensions and audio duration must be positive")

    try:
        with Image.open(image) as source_image:
            image_width, image_height = source_image.size
            source_image.verify()
    except Exception as exc:
        raise InputValidationError(f"Could not read background image {image}: {exc}") from exc

    image_ratio = image_width / image_height
    canvas_ratio = canvas_width / canvas_height
    ratio_error = abs(image_ratio - canvas_ratio)
    if ratio_error > 0.002:
        raise InputValidationError(
            "Image aspect ratio does not match the annotation plan canvas: "
            f"image={image_width}x{image_height} ({image_ratio:.5f}), "
            f"plan={canvas_width}x{canvas_height} ({canvas_ratio:.5f}). "
            "Use a compatible slide or create a plan with the correct canvas/layout."
        )

    actual_duration = _probe_audio_duration(audio)
    duration_difference = abs(actual_duration - planned_duration)
    if duration_difference > duration_tolerance:
        raise InputValidationError(
            "Audio duration does not match the reviewed annotation plan: "
            f"audio={actual_duration:.3f}s, plan={planned_duration:.3f}s, "
            f"difference={duration_difference:.3f}s (allowed {duration_tolerance:.2f}s). "
            "The event timings must be reviewed for this narration before rendering."
        )

    return {
        "image": image,
        "audio": audio,
        "plan": plan_file,
        "canvas": (canvas_width, canvas_height),
        "image_size": (image_width, image_height),
        "audio_duration": actual_duration,
        "plan_duration": planned_duration,
        "duration_difference": duration_difference,
        "event_count": len(plan.get("events", [])),
    }


def _validate_plan(plan_path: Path) -> None:
    validator = PROJECT_ROOT / "validate_math_ink_plan.py"
    subprocess.run(
        [sys.executable, str(validator), str(plan_path)],
        cwd=PROJECT_ROOT,
        check=True,
    )


def _full_decode_check(output_path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg was not found. Install FFmpeg (macOS: brew install ffmpeg).")
    subprocess.run(
        [ffmpeg, "-v", "error", "-i", str(output_path), "-f", "null", "-"],
        cwd=PROJECT_ROOT,
        check=True,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a MathInk annotated lesson from a background image, original teacher audio and a reviewed annotation plan."
    )
    parser.add_argument("--image", required=True, help="Question/background image (PNG/JPG)")
    parser.add_argument("--audio", required=True, help="Original teacher narration (MP3/WAV/MPEG; never enhanced by this runner)")
    parser.add_argument("--plan", required=True, help="Reviewed MathInk annotation plan JSON for this exact lesson")
    parser.add_argument("--output", required=True, help="Output MP4 path")
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--preset", default="ultrafast")
    parser.add_argument("--crf", type=int, default=20)
    parser.add_argument("--duration-tolerance", type=float, default=DEFAULT_DURATION_TOLERANCE_SECONDS)
    parser.add_argument("--check-only", action="store_true", help="Validate inputs and plan without rendering")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.fps < 1 or args.fps > 60:
        raise SystemExit("--fps must be between 1 and 60")
    if args.crf < 0 or args.crf > 51:
        raise SystemExit("--crf must be between 0 and 51")
    if args.duration_tolerance < 0:
        raise SystemExit("--duration-tolerance cannot be negative")

    output = Path(args.output).expanduser().resolve()
    if output.suffix.lower() != ".mp4":
        raise SystemExit("--output must end in .mp4")

    details = validate_inputs(args.image, args.audio, args.plan, args.duration_tolerance)
    print("INPUT CHECK PASSED")
    print(f"  Image:  {details['image']} ({details['image_size'][0]}x{details['image_size'][1]})")
    print(f"  Audio:  {details['audio']} ({details['audio_duration']:.3f}s; original supplied audio)")
    print(f"  Plan:   {details['plan']} ({details['event_count']} events; {details['plan_duration']:.3f}s)")
    print(f"  Canvas: {details['canvas'][0]}x{details['canvas'][1]}")
    print(f"  Timing: {details['duration_difference']:.3f}s media/plan difference")

    _validate_plan(details["plan"])
    if args.check_only:
        print("Check-only mode: validation completed; no video rendered.")
        return 0

    output.parent.mkdir(parents=True, exist_ok=True)
    renderer = PROJECT_ROOT / "render_full_mathink.py"
    cmd = [
        sys.executable, str(renderer),
        "--plan", str(details["plan"]),
        "--background", str(details["image"]),
        "--audio", str(details["audio"]),
        "--output", str(output),
        "--fps", str(args.fps),
        "--preset", args.preset,
        "--crf", str(args.crf),
    ]
    subprocess.run(cmd, cwd=PROJECT_ROOT, check=True)
    _full_decode_check(output)
    print(f"SUCCESS: video rendered and fully decoded: {output}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except InputValidationError as exc:
        print(f"INPUT ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
