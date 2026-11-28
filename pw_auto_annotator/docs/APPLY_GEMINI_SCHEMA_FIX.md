# Apply the Gemini schema-flattening fix

This patch updates the M2 planner only. It does not replace `.env`, `.venv`, input media, or generated work folders.

From inside the existing `pw_auto_annotator` directory, unzip the patch archive with overwrite enabled. The ZIP paths are relative to this project root.

```bash
unzip -o ~/Downloads/PW_MathInk_Gemini_Schema_Fix_Patch.zip -d .
python -m unittest discover -s tests -v
```

Then rerun only the Gemini planner stage; OCR and ASR outputs already exist:

```bash
python generate_mathink_plan.py \
  --bundle work/pw_sample_gemini/analysis_bundle.json \
  --output work/pw_sample_gemini/draft_mathink_plan.json
```

The patch keeps your existing `.env` and local `GEMINI_API_KEY`. Never share the key.
