# MathInk Studio — teacher-assisted automated annotation

**Current status:** M2 lesson analysis and Gemini planner integration are implemented. M3.2 gesture rendering is implemented and locally tested. Live planner evaluation on unseen lessons and the teacher-review interface remain in progress.

MathInk accepts a question/background image and the teacher's **original, unenhanced narration**. It extracts slide text and speech timestamps, proposes semantic mathematical annotations, requires teacher review, and then renders an annotated MP4.

## What is complete

- Reference-conditioned MathInk mathematical handwriting renderer.
- Semantic layout for radicals, vincula, fractions, fences, superscripts and subscripts.
- Configurable CLI renderer (`main.py`) for explicit image, audio, plan and output paths.
- Input preflight checks for files, aspect ratio and audio duration.
- OCR stage (`ocr_question.py`) using Tesseract.
- ASR stage (`transcribe.py`) using MLX Whisper on Apple Silicon or faster-whisper elsewhere.
- M2 orchestration (`prepare_lesson.py`) that creates OCR, transcript and an analysis bundle for any supplied image/audio pair.
- Gemini planner (`generate_mathink_plan.py`) using Google's `google-genai` SDK. Gemini returns a flat event structure that local code compiles into semantic MathInk nodes.
- Local validation for supported glyphs, semantic structures, event references, canvas bounds, event timing, transcript phrases, and gesture geometry.
- OCR-targeted circles and underlines, progressive translucent highlighting, and pressure-aware freehand paths.
- Drafts are marked `needs_teacher_review`; the model does not render student-facing video by itself.
- Original audio is preserved. There is no audio enhancement, denoising, normalization or voice conversion in the pipeline.

## Deployment status — local application, not a hosted service

The Gradio application has been tested locally, but **a public interactive deployment is not currently available**.

The app's default address, `http://127.0.0.1:7860`, is a loopback/local address. It is accessible only from the computer running the app and must not be submitted as a public application URL.

The application runs long-lived OCR, Whisper transcription, Gemini planning, file/session management, and FFmpeg rendering tasks. Hosting it reliably requires a suitable server, Linux-compatible ASR setup, secure Gemini secret configuration, and a storage/session strategy. Those deployment changes were left out of the final submission scope rather than advertising an untested or unreliable URL.

Evaluators can review the public source repository and the committed gesture/assignment demo videos. To interact with the Gradio application, follow the local setup instructions below.

## Setup — core renderer

```bash
brew install ffmpeg tesseract
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Gemini planner dependencies

```bash
python -m pip install -r requirements-ai.txt
python -m pip install mlx-whisper
```

On Apple Silicon, `transcribe.py --backend auto` selects MLX Whisper. If MLX Whisper cannot be installed/imported in the active Python environment, use a compatible Python environment or install `faster-whisper` and run with `--backend faster-whisper`.

Create a local `.env` file; do not commit it:

```bash
cp .env.example .env
```

Set `GEMINI_API_KEY` in `.env`. The configured default is `GEMINI_MODEL=gemini-3.8-flash`. The model can be overridden through the same environment variable. Keep `.env` private and never commit API credentials.

## Run the Gradio application locally

Install the UI dependency:

```bash
python -m pip install -r requirements-ui.txt
```

Load the local environment variables and start the app:

```bash
set -a
source .env
set +a
python app.py
```

Open `http://127.0.0.1:7860` on the same computer running MathInk.

## M0/M1 — run the supplied PW assignment example

```bash
./run_final.sh
```

Or call the configurable CLI directly:

```bash
python3 main.py \
  --image assets/question_bg.png \
  --audio assets/Audio.mpeg \
  --plan plans/full_lesson_math_ink_plan.json \
  --output output/PW_MathInk_Final_Annotated_Video.mp4
```

## M2 — analyse a new teacher lesson

### 1. Upload/choose the new question image and original narration

```bash
python prepare_lesson.py \
  --image /absolute/path/to/question.png \
  --audio /absolute/path/to/teacher.mp3 \
  --workdir work/my_lesson \
  --backend auto
```

This writes:

- `work/my_lesson/ocr.json`
- `work/my_lesson/transcript.json`
- `work/my_lesson/analysis_bundle.json`

Review OCR and transcript before planning. Correct transcription mistakes in `transcript.json` if needed; the teacher's audio file itself is never modified.

### 2. Generate a draft MathInk plan

```bash
python generate_mathink_plan.py \
  --bundle work/my_lesson/analysis_bundle.json \
  --output work/my_lesson/draft_mathink_plan.json
```

The planner uses the actual slide image plus OCR/ASR text and timestamps. It returns semantic MathInk nodes rather than `sqrt(...)` strings or plain text animation.

### 3. Teacher review — mandatory

Open `draft_mathink_plan.json` and inspect every event:

- Does the mathematical step match what the teacher actually said?
- Is the source phrase present in the transcript?
- Are start/end times appropriate?
- Is the equation represented with real semantic radicals/fractions/powers?
- Are x/baseline/size coordinates appropriate for the blank writing region?
- Are path gestures (underline/circle/arrow) drawn in the right place?

Unsupported glyphs, out-of-bounds geometry, non-verbatim source phrases, invalid event references and invalid timelines are rejected by local checks. A structurally valid plan can still contain mathematical mistakes; teacher approval remains necessary.

### 4. Validate before rendering

```bash
python3 main.py \
  --image /absolute/path/to/question.png \
  --audio /absolute/path/to/teacher.mp3 \
  --plan work/my_lesson/draft_mathink_plan.json \
  --output output/my_lesson.mp4 \
  --check-only
```

After the teacher review and a successful preflight, render:

```bash
python3 main.py \
  --image /absolute/path/to/question.png \
  --audio /absolute/path/to/teacher.mp3 \
  --plan work/my_lesson/draft_mathink_plan.json \
  --output output/my_lesson.mp4
```

## Architecture

1. **Input:** background image + original narration.
2. **Perception:** Tesseract OCR + Whisper ASR and timestamps.
3. **Reasoning/planning:** multimodal LLM proposes semantic MathInk events in strict JSON.
4. **Validation:** local checks enforce supported renderer features, glyphs, event references, phrase evidence, timing and geometry.
5. **Teacher review:** approve/correct/remove events before final rendering.
6. **Rendering/export:** MathInk vector ink + original supplied audio + H.264 MP4.

## Current limitations

- Live Gemini planner quality has not yet been verified on unseen lessons in this environment. Unit tests validate planner normalization and rejection rules, not live model quality.
- MathInk currently supports a limited glyph set and a limited set of semantic math nodes. The planner must stay within those capabilities.
- Gesture rendering supports OCR-targeted circles, underlines, progressive translucent highlights, and pressure-aware strokes. Complex free-form diagrams and multi-subject drawing are not yet implemented.
- Teacher review is currently a manual JSON review workflow. A visual timeline and non-JSON annotation controls are future improvements.
- No publicly hosted interactive application is currently available; only the source and demo videos are public. The current UI runs locally.
- A schema-valid plan is not proof of mathematical correctness. Human approval is required before sharing with students.

See `docs/M1_IMPLEMENTATION.md`, `docs/M2_AUTOMATIC_PLANNER.md`, `docs/M2_TEST_REPORT.md`, `docs/ENGINEERING_DECISIONS.md` and `docs/RUN_GUIDE.md`.

### Staged radical notation

For an initial radical hook without a radicand, use `sqrt_open` (for example `d=sqrt_open`) and a later `append_radical` event. For backward compatibility the parser also recognizes `sqrt{ }` as an open radical. A truly empty `sqrt{}` is rejected. OCR gestures such as `circle` use `target_text` and may leave `expression` empty.

To compile a previously saved Gemini JSON response without spending another API request, use `compile_mathink_draft.py` with the same `analysis_bundle.json` and the saved `*.raw_response.json` file.
