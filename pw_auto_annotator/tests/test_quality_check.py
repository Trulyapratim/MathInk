import unittest

from math_expression_parser import parse_math_expression
from quality_check import build_quality_report


class UnifiedQualityCheckTests(unittest.TestCase):

    def make_inputs(self):
        words = [
            {"text": "d", "start": 0.0, "end": 0.2},
            {"text": "equals", "start": 0.2, "end": 0.6},
            {"text": "five", "start": 0.6, "end": 1.0},
        ]

        bundle = {
            "image": {"ocr": {"text": ""}},
            "audio": {
                "duration_seconds": 1.0,
                "transcript": {
                    "segments": [{
                        "start": 0.0,
                        "end": 1.0,
                        "text": "d equals five",
                        "words": words,
                    }]
                },
            },
        }

        plan = {
            "events": [{
                "id": "answer",
                "type": "write_math",
                "start": 0.0,
                "end": 1.0,
                "source_phrase": "d equals five",
                "layout": parse_math_expression("d=5"),
            }]
        }

        return bundle, plan

    def test_combines_alignment_and_advisory_audits(self):
        bundle, plan = self.make_inputs()

        report = build_quality_report(bundle, plan)

        self.assertEqual(report["structural_validation"], "passed")
        self.assertEqual(
            report["transcript_alignment"]["status"], "passed"
        )
        self.assertEqual(
            report["transcript_alignment"]["events_checked"], 1
        )
        self.assertEqual(report["numeric_evidence"]["findings"], [])
        self.assertTrue(report["teacher_review_required"])

    def test_rejects_incorrect_transcript_timing(self):
        bundle, plan = self.make_inputs()
        plan["events"][0]["start"] = 3.0
        plan["events"][0]["end"] = 4.0

        with self.assertRaisesRegex(
            ValueError, "does not align with word timestamps"
        ):
            build_quality_report(bundle, plan)


if __name__ == "__main__":
    unittest.main()
