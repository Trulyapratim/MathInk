# Gemini schema flattening — incident and fix

## Observed failure

The first live request returned:

```text
500 INTERNAL
Limits exceeded while trying to flatten schema. Schema is too complex to process.
```

This is a provider-side schema compilation error, not evidence of an invalid API key, expired key, insufficient quota or a wrong slide/audio file. The request reached Gemini and was rejected while processing the response schema.

## Root cause

The original response schema asked Gemini to generate recursive MathInk trees. A `math_node` could contain `children`, `base`, `script`, `radicand`, `numerator`, `denominator` or `body`, many of which referenced `math_node` again. Each node also carried nullable properties that were irrelevant to most node types. Although recursive references can be supported in constrained ways, their unrolling/flattening can exceed provider complexity limits.

Google's SDK documentation notes that cyclic references are unrolled to a limited degree and may only be used within non-required properties. Google's structured-output guidance recommends simplifying schemas when schema compilation is too complex. Sources: https://googleapis.github.io/python-genai/genai.html and https://ai.google.dev/gemini-api/docs/structured-output

## Implemented fix

1. Gemini now returns a shallow event DTO. The provider schema has no `$ref`, `$defs`, `anyOf` or recursive MathInk node definitions.
2. Math events carry an expression in MathInk's small notation, such as `d=sqrt{(x_2-x_1)^2+(y_2-y_1)^2}`.
3. `math_expression_parser.py` compiles this notation locally into the semantic tree required by the renderer. The radical, fraction, superscript and subscript are still real semantic nodes; they are not rendered as the literal words `sqrt` or `^2`.
4. Gesture events refer to target text visible in OCR. Python derives underline/circle geometry from OCR word boxes.
5. The same local validation remains in force: supported glyphs, transcript phrase, timing, event reference, path bounds, layout size and semantic tree shape. Teacher review remains mandatory.
6. If Gemini returns this specific schema-flattening error again, the client retries once using JSON mode without `response_json_schema`; strict JSON parsing and all local validations still run.

## Verification

- Flat schema serializes to a small object with 11 scalar fields per event and no recursive references.
- Unit tests cover radicals, superscripts, subscripts, fractions, OCR-derived circles/underlines, radical appends and JSON-mode retry.
- Local suite passes 44 tests.
- No live Gemini call has been made by this build environment. The user must rerun the planner locally with their own API key to verify provider acceptance.
