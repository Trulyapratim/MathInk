import unittest
import numpy as np

from render_full_mathink import (
    HighlightOverlay,
    PathOverlay,
    prepare_events,
)


class HighlightRendererTests(unittest.TestCase):

    def setUp(self):
        self.event = {
            "id": "highlight_test",
            "type": "highlight",
            "start": 1.0,
            "end": 2.0,
            "bbox": [20, 20, 120, 40],
            "color": "#FFE36E",
            "opacity": 0.32,
            "target_text": "sample target",
        }

    def test_highlight_is_hidden_at_zero_progress(self):
        renderer = HighlightOverlay((200, 100), self.event)
        frame = np.asarray(renderer.render(0))

        self.assertEqual(int(frame[:, :, 3].max()), 0)

    def test_highlight_reveals_from_left_to_right(self):
        renderer = HighlightOverlay((200, 100), self.event)

        half = np.asarray(renderer.render(0.5))
        complete = np.asarray(renderer.render(1.0))

        self.assertGreater(int(half[40, 65, 3]), 0)
        self.assertEqual(int(half[40, 110, 3]), 0)
        self.assertGreater(int(complete[40, 125, 3]), 0)

    def test_highlight_uses_translucent_ink(self):
        renderer = HighlightOverlay((200, 100), self.event)
        frame = np.asarray(renderer.render(1.0))

        alpha = int(frame[40, 80, 3])
        self.assertGreater(alpha, 50)
        self.assertLess(alpha, 120)

    def test_prepare_events_supports_highlight_type(self):
        prepared = prepare_events(
            {"events": [self.event]},
            (200, 100),
        )

        self.assertIn("highlight_renderer", prepared[0])
        self.assertTrue(
            np.asarray(prepared[0]["static"])[:, :, 3].any()
        )


class PressurePathRendererTests(unittest.TestCase):

    def test_pressure_changes_stroke_thickness(self):
        variable_path = {
            "points": [[20, 80], [150, 80], [280, 80]],
            "width": 12,
            "pressure": [0.5, 0.5, 1.5],
        }

        renderer = PathOverlay((320, 160), [variable_path])
        frame = np.asarray(renderer.render(1.0))

        low_pressure_rows = np.where(frame[:, 40, 3] > 0)[0]
        high_pressure_rows = np.where(frame[:, 260, 3] > 0)[0]

        self.assertGreater(len(low_pressure_rows), 0)
        self.assertGreater(len(high_pressure_rows), len(low_pressure_rows))

    def test_legacy_paths_without_pressure_still_render(self):
        path = {
            "points": [[20, 40], [100, 40], [180, 60]],
            "width": 4,
        }

        frame = np.asarray(
            PathOverlay((220, 100), [path]).render(1.0)
        )

        self.assertTrue(np.any(frame[:, :, 3] > 0))


if __name__ == "__main__":
    unittest.main()
