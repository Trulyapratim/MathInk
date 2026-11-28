# MathInk run guide

## 1. Run the supplied PW assignment example

From the `pw_teacher_ink/pw_auto_annotator` directory:

```bash
brew install ffmpeg
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
./run_final.sh
```

The no-argument script builds the known 11-event plan for the supplied assignment example, runs the regression tests, validates the plan, renders the video with the original teacher audio, and fully decodes the MP4.

Output: `output/PW_MathInk_Final_Annotated_Video.mp4`.

## 2. Run with explicit media paths (M1)

```bash
python3 main.py \
  --image /path/to/question.png \
  --audio /path/to/teacher.mp3 \
  --plan /path/to/reviewed_mathink_plan.json \
  --output output/annotated_lesson.mp4
```

Or, with tests run first:

```bash
./run_final.sh \
  --image /path/to/question.png \
  --audio /path/to/teacher.mp3 \
  --plan /path/to/reviewed_mathink_plan.json \
  --output output/annotated_lesson.mp4
```

Run only the preflight checks (no render):

```bash
python3 main.py \
  --image assets/question_bg.png \
  --audio assets/Audio.mpeg \
  --plan plans/full_lesson_math_ink_plan.json \
  --output output/preflight-only.mp4 \
  --check-only
```

### What the CLI validates

- Image, audio and plan files exist and can be opened.
- The image aspect ratio matches the plan canvas.
- `ffprobe` can read the source audio duration.
- The source audio duration matches `plan.audio.duration_seconds` within 0.25 seconds by default.
- The semantic annotation plan passes `validate_math_ink_plan.py`.
- After rendering, FFmpeg decodes the resulting MP4 from beginning to end.

The original teacher audio is passed to the renderer and muxed as supplied. No audio enhancement is performed.

## 3. M1 scope boundary — read before using different inputs

M1 makes the file paths configurable. It does **not** yet create a correct plan automatically for a new question/audio pair.

The bundled `build_full_mathink_plan.py` and `plans/full_lesson_math_ink_plan.json` are specific to the distance-formula assignment. A new lesson needs a matching MathInk plan with its own equations, event coordinates, action sequence and narration timestamps. Reusing the bundled plan with unrelated content can produce incorrect annotations even when aspect ratio and duration checks pass.

M2 will connect OCR/ASR outputs to an automatic MathInk annotation planner. Teacher review/editing and a Gradio upload interface come after that pipeline can produce plans for new lessons.

## 4. Transcription (optional for the supplied example)

The bundled transcript-derived anchors are already reviewed, so MLX Whisper is not required to rerender the supplied lesson. For a new transcription on Apple Silicon:

```bash
python -m pip install mlx-whisper
python transcribe.py /path/to/teacher.mp3 --backend mlx --output transcript.json
```

Transcription alone does not create a correct MathInk plan; annotation planning and teacher review are still required.

## 5. Troubleshooting

- If `ffmpeg` or `ffprobe` is missing: `brew install ffmpeg`.
- If audio duration differs from the plan by more than the tolerance: review narration and annotation timing; do not silently trim or stretch the teacher's recording.
- If image aspect ratio differs from the plan canvas: use a compatible slide or create a plan with a matching canvas and annotation coordinates.
- If the plan validator fails: fix unsupported math nodes, event references, timing or out-of-bounds drawing paths before rendering.
- FFmpeg 9 compatibility: use `-fps_mode cfr`, not the removed `-vsync cfr` option.


## 6. M2 — run the Gemini automatic planner on a new lesson

Install the optional AI dependencies (Gemini SDK + local Whisper backend):

```bash
python -m pip install -r requirements-ai.txt
python -m pip install mlx-whisper
```

Create `.env` from the example and add the Gemini key locally. Do not paste the key into chat or commit it to Git:

```bash
cp .env.example .env
nano .env
```

Set:

```env
GEMINI_API_KEY=your_private_key
GEMINI_MODEL=gemini-3.8-flash
```

Then analyse the teacher's own image/audio files:

```bash
python prepare_lesson.py \
  --image /absolute/path/to/question.png \
  --audio /absolute/path/to/teacher.mp3 \
  --workdir work/my_lesson \
  --backend auto
```

Generate the AI draft plan:

```bash
python generate_mathink_plan.py \
  --bundle work/my_lesson/analysis_bundle.json \
  --output work/my_lesson/draft_mathink_plan.json
```

The planner sends the slide image and OCR/ASR metadata to Gemini. Inspect and correct the transcript first; then review every generated event before rendering. The planner rejects unsupported glyphs and invalid layout/timing, but it cannot guarantee mathematical correctness.

Validate and render only after teacher approval:

```bash
python main.py \
  --image /absolute/path/to/question.png \
  --audio /absolute/path/to/teacher.mp3 \
  --plan work/my_lesson/draft_mathink_plan.json \
  --output output/my_lesson.mp4 \
  --check-only
```

When the check passes, repeat the command without `--check-only` to render the final MP4. The original teacher audio is used unchanged.
