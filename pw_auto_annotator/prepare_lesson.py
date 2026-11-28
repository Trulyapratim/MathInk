#!/usr/bin/env python3
"""Create OCR, ASR and metadata bundle for a new MathInk lesson.

This stage never modifies the teacher's audio. It writes intermediate artifacts
under the selected work directory for inspection before annotation planning.
"""
from __future__ import annotations
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent


def probe_duration(audio: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe not found. Install FFmpeg: brew install ffmpeg")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(audio)],
        check=True, capture_output=True, text=True,
    )
    try:
        duration = float(result.stdout.strip())
    except ValueError as exc:
        raise RuntimeError(f"Could not read audio duration: {audio}") from exc
    if duration <= 0:
        raise RuntimeError("Audio duration must be positive")
    return duration


def run_json_script(script: Path, args: list[str]) -> None:
    subprocess.run([sys.executable, str(script), *args], cwd=ROOT, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path, help="Question/background image (PNG/JPG)")
    parser.add_argument("--audio", required=True, type=Path, help="Original teacher narration (MP3/WAV/MPEG)")
    parser.add_argument("--workdir", type=Path, default=Path("work/new_lesson"), help="Directory for OCR, transcript and analysis bundle")
    parser.add_argument("--backend", choices=["auto", "mlx", "faster-whisper"], default="auto")
    parser.add_argument("--model", default=None)
    parser.add_argument("--language", default=None, help="Optional language hint, e.g. en or hi")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    args = parser.parse_args()

    image = args.image.expanduser().resolve()
    audio = args.audio.expanduser().resolve()
    if not image.is_file():
        raise SystemExit(f"Image file not found: {image}")
    if not audio.is_file():
        raise SystemExit(f"Audio file not found: {audio}")
    if not shutil.which("tesseract"):
        raise SystemExit("Tesseract executable not found. Install it with: brew install tesseract")

    with Image.open(image) as im:
        width, height = im.size
        im.verify()
    duration = probe_duration(audio)
    workdir = args.workdir.expanduser().resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    ocr_path = workdir / "ocr.json"
    transcript_path = workdir / "transcript.json"
    bundle_path = workdir / "analysis_bundle.json"

    print("[1/3] Running OCR on the supplied slide...", flush=True)
    run_json_script(ROOT / "ocr_question.py", [str(image), "--output", str(ocr_path)])

    print("[2/3] Transcribing the original teacher audio...", flush=True)
    transcribe_args = [str(audio), "--backend", args.backend, "--output", str(transcript_path)]
    if args.model:
        transcribe_args += ["--model", args.model]
    if args.language:
        transcribe_args += ["--language", args.language]
    if args.device:
        transcribe_args += ["--device", args.device]
    if args.compute_type:
        transcribe_args += ["--compute-type", args.compute_type]
    run_json_script(ROOT / "transcribe.py", transcribe_args)

    ocr = json.loads(ocr_path.read_text(encoding="utf-8"))
    transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
    bundle = {
        "schema_version": "1.0",
        "image": {"path": str(image), "filename": image.name, "width": width, "height": height,
                   "aspect_ratio": round(width / height, 6), "ocr": ocr},
        "audio": {"path": str(audio), "filename": audio.name, "duration_seconds": duration,
                   "preservation": "original audio; no enhancement or normalization", "transcript": transcript},
        "analysis": {"transcript_language": transcript.get("language", "auto"),
                     "timestamp_granularity": "word" if any(s.get("words") for s in transcript.get("segments", [])) else "segment",
                     "requires_teacher_review": True}
    }
    bundle_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("[3/3] Analysis bundle ready", flush=True)
    print(f"  Image:      {width}x{height}")
    print(f"  Audio:      {duration:.3f}s (original supplied recording)")
    print(f"  OCR tokens: {len(ocr.get('words', []))}")
    print(f"  ASR chunks: {len(transcript.get('segments', []))}")
    print(f"  Timestamps: {bundle['analysis']['timestamp_granularity']}")
    print(f"  Bundle:     {bundle_path}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f"INPUT ANALYSIS FAILED: command exited with {exc.returncode}", file=sys.stderr)
        raise SystemExit(exc.returncode)
