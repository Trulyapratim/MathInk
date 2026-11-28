# Gemini staged-radical compatibility fix

## Observed Gemini output

The live draft produced this event sequence (from the user's raw JSON inspection):

- `e1`, action `write`, expression `d=sqrt{ }`
- `e2`, action `append_radical`, expression `(x_2-x_1)^2+(y_2-y_1)^2`
- `e5`, action `circle`, expression `""`

These represent two distinct cases, not one generic empty-expression bug.

## Correct interpretation

1. `d=sqrt{ }` is an in-progress teacher gesture: write `d=`, draw the radical hook, then wait for the radicand. MathInk now normalizes this whitespace-only form to a semantic `radical_open` node. The preferred explicit DSL is `d=sqrt_open`.
2. The following `append_radical` event targets `e1`, writes the radicand, and extends the radical vinculum.
3. A `circle` or `underline` event does not write a mathematical expression. Its `expression` is correctly empty; the geometry is derived from OCR `target_text` and its bounding box. For the selected option, `target_text` should identify the visible option text, e.g. `(C)`.

A truly empty `sqrt{}` remains invalid. Empty fractions and empty parentheses remain invalid too.

## Files updated

- `math_expression_parser.py`: supports `sqrt_open` and backward-compatible `sqrt{ }` normalization.
- `math_ink_engine.py`: measures and draws the open radical hook and starter vinculum.
- `render_full_mathink.py`: locates open radical anchors and appends the radicand/bar.
- `generate_mathink_plan.py`: validates `radical_open`, accepts radical continuations targeting it, and updates the Gemini prompt.
- `validate_math_ink_plan.py`: recognizes the new semantic node.
- Tests cover parsing, rendering, plan validation, append behaviour, and OCR circle events.

## Apply

From the project root (`pw_auto_annotator`) with the project's `.venv` active:

```bash
unzip -o ~/Downloads/PW_MathInk_Gemini_Staged_Radical_Fix.zip -d .
python -m unittest discover -s tests -v
```

Then retry the planner using the already prepared analysis bundle. No OCR or Whisper rerun is needed:

```bash
python generate_mathink_plan.py \
  --bundle work/pw_sample_gemini/analysis_bundle.json \
  --output work/pw_sample_gemini/draft_mathink_plan.json
```

The raw Gemini response remains saved beside the draft JSON for diagnosis. Teacher review remains mandatory before rendering.

## Recompile the already-saved response without another API request

The planner saves the original JSON as `draft_mathink_plan.raw_response.json` before local parsing. After applying this patch, preserve a backup and compile that response offline:

```bash
cp work/pw_sample_gemini/draft_mathink_plan.raw_response.json \
   work/pw_sample_gemini/draft_mathink_plan.raw_response.backup.json

python compile_mathink_draft.py \
  --bundle work/pw_sample_gemini/analysis_bundle.json \
  --raw work/pw_sample_gemini/draft_mathink_plan.raw_response.json \
  --output work/pw_sample_gemini/recovered_mathink_plan.json
```

This reuses the existing Gemini response and makes **zero Gemini API calls**. If it validates, inspect `recovered_mathink_plan.json` and preview the lesson before rendering.
