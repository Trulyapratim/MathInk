import copy
import tempfile
import unittest
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from generate_mathink_plan import (
    OUTPUT_SCHEMA, make_gemini_image_part, request_gemini_structured_output,
    validate_and_normalize_draft, validate_math_node_structure,
)
from math_expression_parser import parse_math_expression, MathExpressionError


class MathInkDraftPlannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.bundle = {
            "image": {"filename": "slide.png", "width": 1280, "height": 720, "ocr": {"words": [{"text": "(C)", "bbox": [50, 300, 50, 30]}]}},
            "audio": {
                "filename": "teacher.mp3", "duration_seconds": 12.0,
                "transcript": {"segments": [
                    {"start": 0.0, "end": 6.0, "text": "Find the distance between the points A one two and B four six."},
                    {"start": 6.0, "end": 12.0, "text": "Use the formula d equals five."}
                ]}
            },
            "analysis": {"timestamp_granularity": "segment"}
        }

    def word_timed_bundle(self):
        bundle = copy.deepcopy(self.bundle)

        bundle["audio"]["transcript"]["segments"][1]["words"] = [
            {"text": "Use", "start": 6.1, "end": 6.4},
            {"text": "the", "start": 6.4, "end": 6.5},
            {"text": "formula", "start": 6.5, "end": 7.0},
            {"text": "d", "start": 7.0, "end": 7.2},
            {"text": "equals", "start": 7.2, "end": 7.8},
            {"text": "five.", "start": 7.8, "end": 8.3},
        ]

        return bundle

    def tearDown(self):
        self.temp.cleanup()

    def valid_draft(self):
        return {
            "title": "Distance lesson",
            "events": [
                {
                    "id": "write_answer", "type": "write_math", "start": 7.0, "end": 10.0,
                    "source_phrase": "d equals five", "x": 320, "baseline": 420, "size": 40,
                    "layout": {"type": "row", "children": [
                        {"type": "symbol", "value": "d"},
                        {"type": "operator", "value": "="},
                        {"type": "symbol", "value": "5"}
                    ]},
                    "target_event_id": None, "paths": None, "purpose": None
                },
                {
                    "id": "mark_option", "type": "paths", "start": 10.1, "end": 11.0,
                    "source_phrase": "Use the formula", "x": None, "baseline": None, "size": None,
                    "layout": None, "target_event_id": None,
                    "paths": [{"points": [{"x": 30, "y": 40}, {"x": 60, "y": 42}], "width": 2.5}],
                    "purpose": "Underline the selected option"
                }
            ]
        }

    def test_valid_draft_converts_paths_and_marks_review_required(self):
        plan = validate_and_normalize_draft(self.valid_draft(), self.bundle)
        self.assertEqual(plan["canvas"], {"width": 1280, "height": 720, "source_aspect_ratio": "1280:720", "preserve_source_aspect_ratio": True})
        self.assertEqual(plan["events"][1]["paths"][0]["points"], [[30.0, 40.0], [60.0, 42.0]])
        self.assertEqual(plan["review"]["status"], "needs_teacher_review")

    def test_rejects_unsupported_glyph(self):
        draft = self.valid_draft()
        draft["events"][0]["layout"]["children"][0]["value"] = "q"
        with self.assertRaisesRegex(ValueError, "unsupported glyph"):
            validate_and_normalize_draft(draft, self.bundle)

    def test_rejects_source_phrase_not_in_transcript(self):
        draft = self.valid_draft()
        draft["events"][0]["source_phrase"] = "the teacher says something else"
        with self.assertRaisesRegex(ValueError, "not a verbatim phrase"):
            validate_and_normalize_draft(draft, self.bundle)

    def test_accepts_phrase_aligned_to_word_timestamps(self):
        bundle = self.word_timed_bundle()
        draft = self.valid_draft()
        draft["events"] = draft["events"][:1]
        draft["events"][0]["start"] = 7.0
        draft["events"][0]["end"] = 8.3

        plan = validate_and_normalize_draft(draft, bundle)

        self.assertEqual(len(plan["events"]), 1)

    def test_accepts_1_3_second_rendering_tail(self):
        bundle = self.word_timed_bundle()
        draft = self.valid_draft()
        draft["events"] = draft["events"][:1]
        draft["events"][0]["start"] = 7.0
        draft["events"][0]["end"] = 9.6

        plan = validate_and_normalize_draft(draft, bundle)
        self.assertEqual(len(plan["events"]), 1)

    def test_rejects_rendering_tail_beyond_1_5_seconds(self):
        bundle = self.word_timed_bundle()
        draft = self.valid_draft()
        draft["events"] = draft["events"][:1]
        draft["events"][0]["start"] = 7.0
        draft["events"][0]["end"] = 10.0

        with self.assertRaisesRegex(
            ValueError, "does not align with word timestamps"
        ):
            validate_and_normalize_draft(draft, bundle)

    def test_rejects_event_outside_matching_word_timestamps(self):
        bundle = self.word_timed_bundle()
        draft = self.valid_draft()
        draft["events"] = draft["events"][:1]
        draft["events"][0]["start"] = 9.0
        draft["events"][0]["end"] = 10.0

        with self.assertRaisesRegex(
            ValueError, "does not align with word timestamps"
        ):
            validate_and_normalize_draft(draft, bundle)

    def test_rejects_phrase_that_skips_a_spoken_word(self):
        bundle = self.word_timed_bundle()
        draft = self.valid_draft()
        draft["events"] = draft["events"][:1]
        draft["events"][0]["source_phrase"] = "Use formula"
        draft["events"][0]["start"] = 6.1
        draft["events"][0]["end"] = 7.0

        with self.assertRaisesRegex(ValueError, "not a verbatim phrase"):
            validate_and_normalize_draft(draft, bundle)

    def test_rejects_out_of_canvas_path_point(self):
        draft = self.valid_draft()
        draft["events"][1]["paths"][0]["points"][1]["x"] = 1300
        with self.assertRaisesRegex(ValueError, "out-of-canvas"):
            validate_and_normalize_draft(draft, self.bundle)

    def test_flat_fallback_rejects_missing_required_field(self):
        draft = {
            "title": "Bad plan",
            "events": [{"id": "one", "action": "write", "start": 1, "end": 2,
                        "phrase": "Use the formula", "expression": "d=5", "x": 10,
                        "baseline": 100, "size": 30, "target": ""}]
        }
        with self.assertRaisesRegex(ValueError, "missing required fields.*target_text"):
            validate_and_normalize_draft(draft, self.bundle)

    def test_flat_fallback_rejects_non_finite_timing(self):
        draft = {"title": "Bad plan", "events": [
            {"id": "one", "action": "write", "start": float("nan"), "end": 2,
             "phrase": "Use the formula", "expression": "d=5", "x": 10,
             "baseline": 100, "size": 30, "target": "", "target_text": ""}
        ]}
        with self.assertRaisesRegex(ValueError, "start must be a finite number"):
            validate_and_normalize_draft(draft, self.bundle)

    def test_gemini_schema_is_flat_and_has_no_recursive_refs(self):
        schema_text = __import__("json").dumps(OUTPUT_SCHEMA)
        self.assertNotIn("$ref", schema_text)
        self.assertNotIn("$defs", schema_text)
        event_props = OUTPUT_SCHEMA["properties"]["events"]["items"]["properties"]
        self.assertIn("expression", event_props)
        self.assertIn("target_text", event_props)
        self.assertEqual(len(event_props), 11)
        self.assertIn("highlight", event_props["action"]["enum"])

    def test_flat_draft_compiles_math_expression_and_ocr_circle(self):
        draft = {
            "title": "Distance lesson",
            "events": [
                {"id": "answer", "action": "write", "start": 7.0, "end": 10.0,
                 "phrase": "d equals five", "expression": "d=5", "x": 320,
                 "baseline": 420, "size": 40, "target": "", "target_text": ""},
                {"id": "circle_c", "action": "circle", "start": 10.1, "end": 11.0,
                 "phrase": "Use the formula", "expression": "", "x": 0,
                 "baseline": 0, "size": 0, "target": "", "target_text": "C"}
            ]
        }
        plan = validate_and_normalize_draft(draft, self.bundle)
        self.assertEqual(plan["review"]["status"], "needs_teacher_review")
        self.assertEqual(plan["events"][0]["layout"]["type"], "row")
        self.assertEqual(plan["events"][1]["type"], "paths")
        self.assertGreaterEqual(len(plan["events"][1]["paths"][0]["points"]), 20)

        path = plan["events"][1]["paths"][0]
        self.assertEqual(len(path["pressure"]), len(path["points"]))
        self.assertGreater(max(path["pressure"]) - min(path["pressure"]), 0.1)
        self.assertNotEqual(path["points"][0], path["points"][-1])

        repeated = validate_and_normalize_draft(draft, self.bundle)
        self.assertEqual(plan["events"][1]["paths"], repeated["events"][1]["paths"])

    def test_flat_draft_compiles_ocr_targeted_highlight(self):
        draft = {
            "title": "Reusable highlight test",
            "events": [{
                "id": "highlight_target",
                "action": "highlight",
                "start": 10.1,
                "end": 11.0,
                "phrase": "Use the formula",
                "expression": "",
                "x": 0,
                "baseline": 0,
                "size": 0,
                "target": "",
                "target_text": "C",
            }],
        }

        plan = validate_and_normalize_draft(draft, self.bundle)
        event = plan["events"][0]

        self.assertEqual(event["type"], "highlight")
        self.assertEqual(event["target_text"], "C")
        self.assertEqual(len(event["bbox"]), 4)
        self.assertGreater(event["bbox"][2], 0)
        self.assertGreater(event["bbox"][3], 0)
        self.assertGreater(event["opacity"], 0)
        self.assertLessEqual(event["opacity"], 0.65)

    def test_expression_parser_builds_radical_superscript_and_subscript(self):
        tree = parse_math_expression("d=sqrt{(x_2-x_1)^2+(y_2-y_1)^2}")
        self.assertEqual(tree["type"], "row")
        radical = tree["children"][2]
        self.assertEqual(radical["type"], "radical")
        first_term = radical["radicand"]["children"][0]
        self.assertEqual(first_term["type"], "superscript")
        self.assertEqual(first_term["base"]["type"], "fence")
        self.assertEqual(first_term["base"]["body"]["children"][0]["type"], "subscript")

    def test_expression_parser_supports_fraction(self):
        tree = parse_math_expression(r"frac{d}{t}")
        self.assertEqual(tree["type"], "fraction")
        self.assertEqual(tree["numerator"]["value"], "d")
        self.assertEqual(tree["denominator"]["value"], "t")

    def test_flat_draft_compiles_radical_append_reference(self):
        draft = {
            "title": "Distance lesson",
            "events": [
                {"id": "root_x", "action": "write", "start": 1.0, "end": 5.0,
                 "phrase": "Find the distance", "expression": "d=sqrt{(x_2-x_1)^2}",
                 "x": 320, "baseline": 420, "size": 40, "target": "", "target_text": ""},
                {"id": "root_y", "action": "append_radical", "start": 5.1, "end": 10.0,
                 "phrase": "Use the formula", "expression": "+(y_2-y_1)^2", "x": 0,
                 "baseline": 0, "size": 0, "target": "root_x", "target_text": ""}
            ]
        }
        plan = validate_and_normalize_draft(draft, self.bundle)
        self.assertEqual(plan["events"][1]["type"], "append_radical_term")
        self.assertEqual(plan["events"][1]["target_event_id"], "root_x")

    def test_gesture_target_must_exist_in_ocr(self):
        draft = {
            "title": "Bad gesture",
            "events": [{"id": "circle_z", "action": "circle", "start": 7.0, "end": 10.0,
                        "phrase": "d equals five", "expression": "", "x": 0,
                        "baseline": 0, "size": 0, "target": "", "target_text": "Z"}]
        }
        with self.assertRaisesRegex(ValueError, "Could not locate gesture target"):
            validate_and_normalize_draft(draft, self.bundle)

    def test_expression_parser_rejects_unknown_notation(self):
        with self.assertRaisesRegex(MathExpressionError, "Unsupported character"):
            parse_math_expression("d=\\alpha")


    def test_expression_parser_rejects_truly_empty_radical_group_with_context(self):
        with self.assertRaisesRegex(MathExpressionError, r"Empty brace group.*sqrt\{\}"):
            parse_math_expression("d=sqrt{}")

    def test_expression_parser_accepts_teacher_open_radical_placeholder(self):
        tree = parse_math_expression("d=sqrt{ }")
        self.assertEqual(tree["type"], "row")
        self.assertEqual(tree["children"][2], {"type": "radical_open"})

    def test_semantic_plan_validator_accepts_open_radical_node(self):
        from validate_math_ink_plan import walk
        errors = []
        walk({"type": "radical_open"}, errors)
        self.assertEqual(errors, [])

    def test_expression_parser_rejects_empty_parentheses_with_context(self):
        with self.assertRaisesRegex(MathExpressionError, r"Empty parenthesized group.*\(\)"):
            parse_math_expression("d=()")

    def test_expression_parser_rejects_empty_fraction_component(self):
        with self.assertRaisesRegex(MathExpressionError, r"Empty brace group.*frac\{\}\{t\}"):
            parse_math_expression("frac{}{t}")

    def test_flat_draft_reports_event_and_expression_for_empty_group(self):
        draft = {
            "title": "Malformed radical",
            "events": [{
                "id": "e1", "action": "write", "start": 1.0, "end": 3.0,
                "phrase": "Use the formula d equals five", "expression": "d=sqrt{}",
                "x": 100, "baseline": 200, "size": 30,
                "target": "", "target_text": ""
            }]
        }
        with self.assertRaisesRegex(ValueError, r"Event e1 has an invalid MathInk expression.*d=sqrt\{\}"):
            validate_and_normalize_draft(draft, self.bundle)

    def test_rejects_row_without_children_before_renderer(self):
        malformed = {"type": "row"}
        with self.assertRaisesRegex(ValueError, "row node must contain"):
            validate_math_node_structure(malformed, event_id="broken")

    def test_rejects_fence_without_body(self):
        malformed = {"type": "fence", "open": "(", "close": ")"}
        with self.assertRaisesRegex(ValueError, "fence node requires"):
            validate_math_node_structure(malformed, event_id="broken")

    def test_accepts_nested_radical_with_superscript(self):
        tree = {
            "type": "radical",
            "radicand": {"type": "row", "children": [
                {"type": "superscript", "base": {"type": "symbol", "value": "x"},
                 "script": {"type": "symbol", "value": "2"}}
            ]}
        }
        validate_math_node_structure(tree, event_id="nested")

    def test_flat_draft_compiles_open_radical_then_appends_radicand_and_circle(self):
        from render_full_mathink import prepare_events

        draft = {
            "title": "Distance lesson with staged radical",
            "events": [
                {"id": "e1", "action": "write", "start": 1.0, "end": 4.0,
                 "phrase": "Find the distance between the points", "expression": "d=sqrt{ }",
                 "x": 100, "baseline": 200, "size": 30, "target": "", "target_text": ""},
                {"id": "e2", "action": "append_radical", "start": 4.1, "end": 8.0,
                 "phrase": "Use the formula d equals five", "expression": "(x_2-x_1)^2",
                 "x": 0, "baseline": 0, "size": 0, "target": "e1", "target_text": ""},
                {"id": "e3", "action": "circle", "start": 8.1, "end": 9.0,
                 "phrase": "Use the formula d equals five", "expression": "",
                 "x": 0, "baseline": 0, "size": 0, "target": "", "target_text": "(C)"}
            ]
        }
        plan = validate_and_normalize_draft(draft, self.bundle)
        self.assertEqual(plan["events"][0]["layout"]["children"][2]["type"], "radical_open")
        self.assertEqual(plan["events"][1]["type"], "append_radical_term")
        self.assertEqual(plan["events"][2]["type"], "paths")
        prepared = prepare_events(plan, (1280, 720))
        self.assertEqual(len(prepared), 3)
        self.assertGreater(len(prepared[0]["renderer"].paths), 0)
        self.assertGreater(len(prepared[1]["renderer"].paths), 0)

    def test_gemini_request_uses_image_and_json_schema(self):
        class FakeGenerateContentConfig:
            def __init__(self, **kwargs):
                self.values = kwargs

        class FakeModels:
            def __init__(self):
                self.call = None
            def generate_content(self, **kwargs):
                self.call = kwargs
                return SimpleNamespace(text='{"title":"ok","events":[]}')

        models = FakeModels()
        client = SimpleNamespace(models=models)
        types = SimpleNamespace(GenerateContentConfig=FakeGenerateContentConfig)
        image_part = object()
        payload = {"transcript": {"segments": []}}
        request_gemini_structured_output(
            client, types, model="gemini-3.8-flash", payload=payload,
            image_part=image_part, max_output_tokens=4000,
        )
        self.assertEqual(models.call["model"], "gemini-3.8-flash")
        self.assertIs(models.call["contents"][1], image_part)
        self.assertIn('"transcript"', models.call["contents"][0])
        self.assertEqual(models.call["config"].values["response_mime_type"], "application/json")
        self.assertEqual(models.call["config"].values["response_json_schema"], OUTPUT_SCHEMA)

    def test_gemini_schema_complexity_retries_without_schema(self):
        class FakeConfig:
            def __init__(self, **kwargs):
                self.values = kwargs

        class FakeModels:
            def __init__(self):
                self.calls = []
            def generate_content(self, **kwargs):
                self.calls.append(kwargs)
                if len(self.calls) == 1:
                    raise RuntimeError("500 INTERNAL: Limits exceeded while trying to flatten schema. Schema is too complex to process.")
                return SimpleNamespace(text='{"title":"ok","events":[]}')

        models = FakeModels()
        client = SimpleNamespace(models=models)
        types = SimpleNamespace(GenerateContentConfig=FakeConfig)
        with patch("builtins.print"):
            response = request_gemini_structured_output(
                client, types, model="gemini-3.8-flash", payload={},
                image_part=object(), max_output_tokens=1000,
            )
        self.assertEqual(response.text, '{"title":"ok","events":[]}')
        self.assertEqual(len(models.calls), 2)
        self.assertIn("response_json_schema", models.calls[0]["config"].values)
        self.assertNotIn("response_json_schema", models.calls[1]["config"].values)

    def test_gemini_image_part_uses_sdk_bytes_factory(self):
        class FakePart:
            received = None
            @classmethod
            def from_bytes(cls, **kwargs):
                cls.received = kwargs
                return "fake-image-part"

        fake_google = ModuleType("google")
        fake_genai = ModuleType("google.genai")
        fake_genai.types = SimpleNamespace(Part=FakePart)
        fake_google.genai = fake_genai
        with tempfile.TemporaryDirectory() as temp_dir:
            image_path = Path(temp_dir) / "slide.png"
            from PIL import Image
            Image.new("RGB", (30, 20), "white").save(image_path)
            with patch.dict(sys.modules, {"google": fake_google, "google.genai": fake_genai}):
                result = make_gemini_image_part(image_path)
        self.assertEqual(result, "fake-image-part")
        self.assertEqual(FakePart.received["mime_type"], "image/jpeg")
        self.assertTrue(FakePart.received["data"].startswith(b"\xff\xd8"))

    def test_review_metadata_records_the_actual_model_override(self):
        plan = validate_and_normalize_draft(self.valid_draft(), self.bundle, model_name="gemini-custom-test")
        self.assertEqual(plan["review"]["generated_by"], "gemini-custom-test")


if __name__ == "__main__":
    unittest.main()
