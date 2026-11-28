# Gemini empty MathInk expression diagnostic

## Observed failure

The first live response reached local compilation but failed with `Event e1 has an invalid MathInk expression: Empty mathematical expression`. The model had returned an expression containing an empty group/parenthesized expression (for example `sqrt{}`, `frac{}{t}`, or `()`), rather than a valid semantic expression. The exact raw response was not previously preserved, so the precise expression needs to be confirmed on the next run.

## Changes

- The prompt now explicitly forbids empty mathematical groups or parentheses.
- The expression parser reports the offending source expression when an empty group/parenthesized expression is encountered.
- The raw Gemini JSON response is saved next to the requested output as `<output-stem>.raw_response.json` before parsing/validation.
- A failed validation reports the raw-response file path. This avoids spending another API call simply to inspect malformed output.
- Tests cover empty radicals, empty fraction components, and event-level diagnostic context.

## Important

Do not auto-fill an empty radical/fraction. The missing mathematics cannot be inferred safely. The teacher or planner prompt must supply the correct expression and revalidate it.
