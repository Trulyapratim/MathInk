import unittest

from math_expression_parser import parse_math_expression
from semantic_alignment_audit import (
    audit_semantic_alignment,
    numeric_literals_in_math,
)


class SemanticAlignmentAuditTests(unittest.TestCase):

    def make_bundle(self):
        words = [
            {"text": "three", "start": 0.0, "end": 0.4},
            {"text": "plus", "start": 0.4, "end": 0.7},
            {"text": "four", "start": 0.7, "end": 1.1},
            {"text": "nine", "start": 3.0, "end": 3.4},
            {"text": "sixteen", "start": 4.0, "end": 4.5},
        ]

        return {
            "image": {"ocr": {"text": "Distance question"}},
            "audio": {
                "transcript": {
                    "segments": [
                        {"start": 0, "end": 5, "words": words}
                    ]
                }
            },
        }

    def test_flags_numbers_not_yet_spoken_or_visible(self):
        bundle = self.make_bundle()
        plan = {
            "events": [{
                "id": "premature",
                "start": 1.0,
                "end": 2.0,
                "layout": parse_math_expression("d=sqrt{9+16}"),
            }]
        }

        report = audit_semantic_alignment(bundle, plan)

        self.assertEqual(
            report["findings"][0]["unsupported_numeric_literals"],
            ["9", "16"],
        )

    def test_accepts_numbers_spoken_before_event_completion(self):
        bundle = self.make_bundle()
        plan = {
            "events": [{
                "id": "aligned",
                "start": 1.0,
                "end": 4.8,
                "layout": parse_math_expression("d=sqrt{9+16}"),
            }]
        }

        report = audit_semantic_alignment(bundle, plan)

        self.assertEqual(report["findings"], [])

    def test_does_not_treat_subscripts_and_powers_as_values(self):
        tree = parse_math_expression(
            "d=sqrt{(x_2-x_1)^2+(y_2-y_1)^2}"
        )

        self.assertEqual(numeric_literals_in_math(tree), set())


if __name__ == "__main__":
    unittest.main()
