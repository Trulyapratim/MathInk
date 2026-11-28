import json
import unittest
from pathlib import Path

from math_ink_engine import ROOT, glyph, row_measure
from validate_math_ink_plan import walk


class FullLessonPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((ROOT / "plans/full_lesson_math_ink_plan.json").read_text())
        cls.events = cls.plan["events"]

    def test_complete_timeline_has_all_teaching_stages(self):
        ids = [e["id"] for e in self.events]
        expected = {
            "underline_given_coordinates", "write_general_2d_formula",
            "extend_formula_with_z_term", "write_x_coordinate_substitution",
            "append_y_coordinate_substitution", "write_3_4_squared",
            "write_9_plus_16", "write_root_25", "write_final_distance",
            "circle_option_c"
        }
        self.assertTrue(expected.issubset(set(ids)))
        self.assertEqual(len(ids), len(set(ids)))

    def test_every_math_node_has_a_supported_glyph(self):
        for event in self.events:
            if event["type"] not in {"write_math", "append_radical_term"}:
                continue
            errors = []
            walk(event["layout"], errors, event["id"])
            self.assertEqual(errors, [])
            row_measure(event["layout"], event.get("size", 39))

    def test_radical_appends_reference_a_previously_written_line(self):
        seen = set()
        for event in self.events:
            if event["type"] == "append_radical_term":
                self.assertIn(event["target_event_id"], seen)
            seen.add(event["id"])

    def test_all_events_fit_the_narration(self):
        duration = self.plan["audio"]["duration_seconds"]
        previous_start = -1
        for event in self.events:
            self.assertGreaterEqual(event["start"], previous_start)
            self.assertGreater(event["end"], event["start"])
            self.assertLessEqual(event["end"], duration)
            previous_start = event["start"]

    def test_superscript_two_uses_teacher_reference_sample(self):
        self.assertTrue(glyph("²").reference)

    def test_final_answer_is_a_clean_mathematical_result(self):
        event = next(e for e in self.events if e["id"] == "write_final_distance")
        values = [node.get("value") for node in event["layout"]["children"]]
        self.assertEqual(values, ["d", "=", "5"])


if __name__ == "__main__":
    unittest.main()
