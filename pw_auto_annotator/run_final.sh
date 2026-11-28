#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  echo "FFmpeg and ffprobe are required. On macOS: brew install ffmpeg" >&2
  exit 1
fi

if [[ $# -eq 0 ]]; then
  # Reproducible assignment example. This plan is specific to the supplied PW lesson.
  python3 build_full_mathink_plan.py
  python3 -m unittest discover -s tests -v
  python3 main.py \
    --image assets/question_bg.png \
    --audio assets/Audio.mpeg \
    --plan plans/full_lesson_math_ink_plan.json \
    --output output/PW_MathInk_Final_Annotated_Video.mp4 \
    --fps 24 --preset ultrafast --crf 20
else
  # Input-driven mode: caller must supply a reviewed plan for the supplied lesson.
  python3 -m unittest discover -s tests -v
  python3 main.py "$@"
fi
