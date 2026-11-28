import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from main import InputValidationError, validate_inputs


class InputValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.image = self.root / "question.png"
        self.audio = self.root / "teacher.mp3"
        self.plan = self.root / "plan.json"
        Image.new("RGB", (1600, 900), "white").save(self.image)
        self.audio.write_bytes(b"test-audio-placeholder")
        self._write_plan(duration=70.805, width=1280, height=720)

    def tearDown(self):
        self.temp_dir.cleanup()

    def _write_plan(self, duration, width, height):
        self.plan.write_text(json.dumps({
            "canvas": {"width": width, "height": height},
            "audio": {"duration_seconds": duration},
            "events": [{"id": "test-event"}],
        }))

    @patch("main._probe_audio_duration", return_value=70.848)
    def test_accepts_matching_16_by_9_image_and_audio_duration(self, probe):
        result = validate_inputs(self.image, self.audio, self.plan)
        self.assertEqual(result["canvas"], (1280, 720))
        self.assertAlmostEqual(result["duration_difference"], 0.043, places=3)
        probe.assert_called_once()

    @patch("main._probe_audio_duration", return_value=70.848)
    def test_rejects_image_with_wrong_aspect_ratio(self, probe):
        Image.new("RGB", (1200, 900), "white").save(self.image)
        with self.assertRaisesRegex(InputValidationError, "aspect ratio"):
            validate_inputs(self.image, self.audio, self.plan)
        probe.assert_not_called()

    @patch("main._probe_audio_duration", return_value=95.0)
    def test_rejects_audio_duration_that_does_not_match_plan(self, probe):
        with self.assertRaisesRegex(InputValidationError, "Audio duration does not match"):
            validate_inputs(self.image, self.audio, self.plan)

    def test_rejects_missing_background(self):
        with self.assertRaisesRegex(InputValidationError, "does not exist"):
            validate_inputs(self.root / "missing.png", self.audio, self.plan)

    def test_rejects_invalid_plan_json(self):
        self.plan.write_text("{broken json")
        with self.assertRaisesRegex(InputValidationError, "not valid JSON"):
            validate_inputs(self.image, self.audio, self.plan)


if __name__ == "__main__":
    unittest.main()
