import unittest

from render import validate_plan
from validate_distance import solve
from validate_timeline import tokens
from stroke_font import make_stroke_schedule, path_prefix


class DistanceSolverTests(unittest.TestCase):
    def test_supplied_question_returns_five_and_option_c(self):
        result = solve("Find distance between A (1, 2) and (4, 6). (A) 3 (B) 4 (C) 5 (D) 6")
        self.assertEqual(result["delta_x"], "3")
        self.assertEqual(result["delta_y"], "4")
        self.assertEqual(result["squared_distance"], "25")
        self.assertEqual(result["distance_exact"], "5")
        self.assertEqual(result["distance_numeric"], 5.0)

    def test_missing_coordinate_pair_fails(self):
        with self.assertRaises(ValueError):
            solve("Only point A (1, 2) is present")


class RendererValidationTests(unittest.TestCase):
    def setUp(self):
        self.valid_plan = {
            "events": [{
                "id": "e1", "type": "write", "start": 1.0, "end": 2.0,
                "x": 0.25, "y": 0.3, "text": "test"
            }]
        }

    def test_valid_plan_passes(self):
        self.assertEqual(validate_plan(self.valid_plan, 10.0), [])

    def test_event_after_audio_is_rejected(self):
        self.valid_plan["events"][0]["end"] = 12.0
        self.assertTrue(validate_plan(self.valid_plan, 10.0))

    def test_out_of_bounds_write_is_rejected(self):
        self.valid_plan["events"][0]["x"] = 1.2
        self.assertTrue(validate_plan(self.valid_plan, 10.0))


class TranscriptTokenTests(unittest.TestCase):
    def test_english_numbers_and_devanagari_are_tokenized(self):
        self.assertEqual(tokens("Point A has 2 units"), ["point", "a", "has", "2", "units"])
        self.assertEqual(tokens("दूरी पाँच इकाई"), ["दूरी", "पाँच", "इकाई"])


class PenStrokeTests(unittest.TestCase):
    def test_schedule_uses_vector_strokes_and_pen_lift_pauses(self):
        schedule = make_stroke_schedule("xy", 100, 100, 36, 2.0, 4.0)
        self.assertTrue(any(item["kind"] == "stroke" for item in schedule))
        self.assertTrue(any(item["kind"] == "pause" for item in schedule))
        self.assertAlmostEqual(schedule[0]["start"], 2.0)
        self.assertAlmostEqual(schedule[-1]["end"], 4.0)
        stroke = next(item for item in schedule if item["kind"] == "stroke")
        self.assertGreaterEqual(len(stroke["points"]), 2)

    def test_path_prefix_interpolates_the_current_pen_position(self):
        self.assertEqual(path_prefix([(0, 0), (10, 0)], 0.5), [(0, 0), (5.0, 0.0)])

    def test_unknown_character_fails_loudly(self):
        with self.assertRaises(ValueError):
            make_stroke_schedule("x€", 0, 0, 36, 0, 1)


if __name__ == "__main__":
    unittest.main()
