# M2 — Automatic lesson analysis and MathInk draft planning

## Goal

M2 accepts a new background image and the teacher's original audio, extracts OCR and timestamped speech, then asks a multimodal LLM to propose a **draft** MathInk semantic plan. Every draft remains subject to teacher review before rendering. Audio enhancement is intentionally not part of this product.

## Pipeline

1. `prepare_lesson.py` validates input paths, reads image dimensions and audio duration, runs Tesseract OCR, runs the selected Whisper backend, and writes an `analysis_bundle.json`.
2. `generate_mathink_plan.py` uses Google's `google-genai` SDK to send the slide image and OCR/ASR bundle to the configured Gemini model. Gemini returns a flat event DTO; local code compiles mathematical expressions into MathInk's semantic tree (`row`, `radical`, `fraction`, `superscript`, `subscript`, etc.).
3. Local validation checks event times, references, canvas bounds, supported glyphs, transcript source phrases and semantic layout. The plan is marked `needs_teacher_review`.
4. The teacher inspects and edits the JSON plan.
5. `main.py` validates the reviewed plan and renders with the exact original audio file.

## Setup (macOS Apple Silicon)

Core dependencies:

```bash
brew install ffmpeg tesseract
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

ASR and planner dependencies are optional and installed separately:

```bash
python -m pip install mlx-whisper
python -m pip install -r requirements-ai.txt
```

If MLX Whisper cannot be installed for the active Python version, use a compatible Python version/environment or install `faster-whisper` and run with `--backend faster-whisper`.

Create a local API-key file (never commit it):

```bash
cp .env.example .env
```

Set `GEMINI_API_KEY` in `.env`. The configured `GEMINI_MODEL` default is `gemini-3.8-flash` and can be overridden.

## Run M2 on a new lesson

```bash
python prepare_lesson.py \
  --image /absolute/path/to/question.png \
  --audio /absolute/path/to/teacher.mp3 \
  --workdir work/my_lesson \
  --backend auto
```

Inspect these files before planning:

- `work/my_lesson/ocr.json`
- `work/my_lesson/transcript.json`
- `work/my_lesson/analysis_bundle.json`

Generate a draft annotation plan:

```bash
python generate_mathink_plan.py \
  --bundle work/my_lesson/analysis_bundle.json \
  --output work/my_lesson/draft_mathink_plan.json
```

**Teacher review is mandatory.** Open the generated JSON, review each event's equation, source phrase, start/end time, coordinates and event ordering. Correct or remove any questionable event. The validator rejects unsupported glyphs, invalid references, out-of-bounds geometry and source phrases that are not present in the transcript.

Validate the reviewed plan without rendering:

```bash
python main.py \
  --image /absolute/path/to/question.png \
  --audio /absolute/path/to/teacher.mp3 \
  --plan work/my_lesson/draft_mathink_plan.json \
  --output output/my_lesson.mp4 \
  --check-only
```

Only after review and a clean check, render:

```bash
python main.py \
  --image /absolute/path/to/question.png \
  --audio /absolute/path/to/teacher.mp3 \
  --plan work/my_lesson/draft_mathink_plan.json \
  --output output/my_lesson.mp4
```

## Important boundaries in M2

- OCR + ASR + LLM planning is automated; the teacher remains responsible for approving mathematical correctness and teaching intent.
- The model receives the slide image as well as OCR so it can reason about printed content and visible space. OCR may still miss diagrams or ambiguous handwriting.
- The current renderer has a limited glyph set and MathInk supports only its existing semantic node/event types. The planner is instructed to stay within those limits; local validation rejects unsupported output.
- Path events draw strokes such as underlines and circles, with optional pressure-aware rendering. M3.2 adds progressive translucent highlights. General diagram construction is not yet supported.
- This is an M2 draft planner, not yet the final teacher-facing UI. Manual JSON review is the temporary review workflow; Gradio review comes after the planner is evaluated on multiple unseen lessons.
- The teacher's original audio is preserved. No denoising, reverb removal, loudness normalization or voice conversion is run.
- A correct JSON schema does not guarantee mathematically correct content. Independent validation and teacher approval remain required.


## Staged radical writing

Gemini may represent the teacher's sequence as an initial event such as `d=sqrt{ }`, followed by an `append_radical` event containing the radicand. MathInk normalizes this whitespace-only placeholder to a `radical_open` semantic node: the first event draws the hook and a short starter vinculum; the later event writes the radicand and extends the vinculum. A truly empty `sqrt{}` remains invalid, and empty fraction components remain invalid. Gesture actions such as `circle` may correctly use an empty `expression` because their geometry is derived from OCR `target_text`.
