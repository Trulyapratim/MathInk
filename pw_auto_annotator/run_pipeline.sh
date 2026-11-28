#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

IMAGE="${1:-assets/question_bg.png}"
AUDIO="${2:-assets/Audio.mpeg}"
PLAN="${3:-annotation_plan.json}"
OUTPUT="${4:-output/PW_automated_annotation_final.mp4}"
TRANSCRIPT="${5:-transcript.json}"

for command in ffmpeg ffprobe; do
  command -v "$command" >/dev/null || { echo "Missing dependency: $command" >&2; exit 1; }
done

echo "[1/4] Extracting slide text and layout..."
python ocr_question.py "$IMAGE" --output question_ocr.json

echo "[2/4] Verifying the supplied distance calculation..."
python validate_distance.py --ocr-json question_ocr.json --output math_check.json

if [[ -f "$TRANSCRIPT" && "${FORCE_TRANSCRIBE:-0}" != "1" ]]; then
  echo "[3/4] Reusing existing transcript: $TRANSCRIPT"
  echo "Set FORCE_TRANSCRIBE=1 to run ASR again."
else
  echo "[3/4] Transcribing narration with word timestamps..."
  python transcribe.py "$AUDIO" --backend auto --output "$TRANSCRIPT"
fi

DURATION="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$AUDIO")"
echo "Audio duration: ${DURATION}s"

# This script belongs to the legacy pre-MathInk renderer. It intentionally does not
# call an LLM. For the current input-driven MathInk pipeline, use:
#   python prepare_lesson.py --image ... --audio ... --workdir ...
#   python generate_mathink_plan.py --bundle ... --output ...
#   python main.py --image ... --audio ... --plan ... --output ...
echo "Legacy renderer pipeline: using the supplied reviewed plan; no API provider is called."

if [[ ! -f "$PLAN" ]]; then
  echo "Annotation plan not found: $PLAN" >&2
  echo "Create it from the reviewed transcript, or provide a reviewed plan JSON." >&2
  exit 2
fi

# Always validate transcript anchors, math and timing immediately before render.
python validate_timeline.py --plan "$PLAN" --transcript "$TRANSCRIPT" \
  --math-check math_check.json --duration "$DURATION"

echo "Rendering plan: $PLAN"
python render.py --image "$IMAGE" --audio "$AUDIO" --plan "$PLAN" --output "$OUTPUT"
echo "Finished: $OUTPUT"
python verify_media.py --source-audio "$AUDIO" --video "$OUTPUT" --output output/media_qa_report.json
echo "Media QA report: output/media_qa_report.json"
