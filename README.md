# MathInk Studio

**Teacher-assisted, AI-powered mathematical annotation for educational videos.**

MathInk Studio turns a teacher's question slide and original narration into a synchronized annotated lesson video. It combines OCR, Whisper speech transcription, Google Gemini-assisted planning, semantic mathematical rendering, and annotation gestures.

## Project links

- **Application source and setup:** [pw_auto_annotator/](pw_auto_annotator/)
- **Detailed project README:** [Project README](pw_auto_annotator/README.md)
- **Architecture and research:** [Architecture and Research](pw_auto_annotator/docs/ARCHITECTURE_AND_RESEARCH.md)
- **Engineering decisions:** [Engineering Decisions](pw_auto_annotator/docs/ENGINEERING_DECISIONS.md)

## Demo videos

- **Gesture and highlighting demo:** [MathInk Gesture Demo](pw_auto_annotator/output/MathInk_Gesture_Demo.mp4)
- **Assignment final lesson:** [PW MathInk Final Annotated Video](pw_auto_annotator/output/PW_MathInk_Final_Annotated_Video.mp4)

The gesture demo is the separately reviewed M3.2 integration lesson. The assignment video is the authoritative 11-event lesson output.

## Features

- Slide analysis using Tesseract OCR.
- Speech transcription and timestamps using Whisper.
- Gemini-based annotation planning.
- Semantic mathematical handwriting and staged radicals.
- OCR-targeted circles and underlines.
- Progressive highlighting and pressure-aware freehand strokes.
- Plan validation and synchronized MP4 rendering.
- Original teacher narration preserved.

## Run locally

Prerequisites: Python 3, FFmpeg, and Tesseract OCR.

```bash
cd pw_auto_annotator
brew install ffmpeg tesseract
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -r requirements-ui.txt
python -m pip install -r requirements-ai.txt
python -m pip install mlx-whisper
cp .env.example .env
```

Add your Gemini API key to `.env`, then load the variables and launch the app:

```bash
set -a
source .env
set +a
python app.py
```

Open http://127.0.0.1:7860.

Fresh AI planning requires a configured Gemini API key. The review workflow can also restore a previously generated lesson session.

## Testing

```bash
python -m unittest discover -s tests -v
```

Latest local regression result: **73 tests passed**.

## Current status and limitations

- The existing annotation JSON format was deliberately preserved for this submission.
- Teacher review remains mandatory.
- The current Gradio review workflow uses manual JSON editing.
- Fresh Gemini planning needs a configured API key and should be evaluated on unseen lessons.
- Quality reports can flag uncovered narration spans; these must be reviewed by the teacher.
- Visual timeline editing and richer teacher-facing annotation controls are future improvements.

See the detailed README and `pw_auto_annotator/docs/` for implementation details, engineering decisions, test notes, and the roadmap.
