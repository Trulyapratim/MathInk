import unittest

from teaching_coverage_audit import audit_teaching_coverage


class TeachingCoverageAuditTests(unittest.TestCase):

    def make_bundle(self):
        spoken = [
            "Hello", "find", "the", "distance", "between",
            "the", "points", "A", "1", "2", "and", "4", "6",
            "distance", "formula"
        ]

        words = [
            {
                "text": word,
                "start": index * 0.4,
                "end": (index + 1) * 0.4,
            }
            for index, word in enumerate(spoken)
        ]

        return {
            "image": {
                "ocr": {
                    "text": (
                        "Find the distance between the points "
                        "A (1, 2) and (4, 6)"
                    )
                }
            },
            "audio": {
                "transcript": {
                    "segments": [
                        {
                            "start": 0,
                            "end": len(words) * 0.4,
                            "text": " ".join(spoken),
                            "words": words,
                        }
                    ]
                }
            }
        }

    def test_slide_reading_is_not_reported_as_missing_annotation(self):
        report = audit_teaching_coverage(
            self.make_bundle(), {"events": []}
        )

        self.assertGreater(
            report["math_words_already_visible_on_slide"], 0
        )

    def test_later_repeated_math_words_remain_uncovered(self):
        report = audit_teaching_coverage(
            self.make_bundle(), {"events": []}
        )

        uncovered = " ".join(
            span["text"] for span in report["uncovered_spans"]
        )

        self.assertIn("distance", uncovered)
        self.assertIn("formula", uncovered)


if __name__ == "__main__":
    unittest.main()
