# MathInk word-aligned teacher review patch

This patch contains a proposed 10-event MathInk plan corrected using the uploaded MLX Whisper word-level transcript and the Gemini draft. It is a **teacher-review draft**, not an approved final plan.

## Included
- `plans/gemini_word_aligned_teacher_review.json` — word-anchored annotation timeline
- `docs/GEMINI_WORD_ALIGNED_REVIEW.md` — timing table, transcript anchors and review notes
- `output/gemini_word_aligned_review.mp4` — review render using the original, unenhanced audio
- `output/gemini_word_aligned_review_contact.jpg` — key-frame contact sheet
- `output/gemini_word_aligned_media_probe.json` — media metadata

## Apply to the local project
From the project root (`pw_auto_annotator`) with `.venv` active:

```bash
unzip -o ~/Downloads/PW_MathInk_Word_Aligned_Review_Patch.zip -d .
```

## Validate only (does not render)

```bash
python main.py \
  --image assets/question_bg.png \
  --audio assets/Audio.mpeg \
  --plan plans/gemini_word_aligned_teacher_review.json \
  --output output/teacher_review.mp4 \
  --check-only
```

## Render after teacher review
Only after reviewing all equations, timing and positions, omit `--check-only` and render to a new output filename.

The plan preserves the original teacher audio. No audio enhancement is applied.
