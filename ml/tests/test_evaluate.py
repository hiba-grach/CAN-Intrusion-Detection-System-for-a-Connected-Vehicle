import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import evaluate


class SmoothingTests(unittest.TestCase):
    def test_non_binary_predictions_are_rejected_before_integer_conversion(self):
        with self.assertRaisesRegex(ValueError, "binary"):
            evaluate.smooth_2of3([0.5, 1.0])

    def test_skipped_window_is_a_negative_vote(self):
        alarm = evaluate.smooth_2of3([1, 0, 1], [0, 2, 3])
        self.assertEqual(alarm.tolist(), [0, 0, 0])

    def test_consecutive_windows_still_use_two_of_three(self):
        alarm = evaluate.smooth_2of3([1, 0, 1], [0, 1, 2])
        self.assertEqual(alarm.tolist(), [0, 0, 1])

    def test_smoothing_rejects_non_increasing_window_ids(self):
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            evaluate.smooth_2of3([1, 0], [1, 1])


class EventReportTests(unittest.TestCase):
    def test_alarm_smoothing_resets_at_segment_boundary(self):
        windows = pd.DataFrame({
            "source": ["normal", "normal"],
            "seg": [0, 1],
            "w": [0, 0],
            "t_start_us": [0, 100_000],
            "burst_id": [-1, -1],
            "n_T": [0, 0],
            "label_any": [0, 0],
        })

        report = evaluate.event_report(windows, np.array([1, 1]), 100)

        self.assertEqual(report.loc["normal", "false_alarm_windows"], 0)
        self.assertEqual(report.loc["normal", "false_alarm_events"], 0)

    def test_reports_distinguish_alarm_windows_from_alarm_events(self):
        windows = pd.DataFrame({
            "source": ["normal"] * 3,
            "seg": [0] * 3,
            "w": [0, 1, 2],
            "t_start_us": [0, 100_000, 200_000],
            "burst_id": [-1] * 3,
            "n_T": [0] * 3,
            "label_any": [0] * 3,
        })

        report = evaluate.event_report(windows, np.array([1, 1, 1]), 100)

        self.assertEqual(report.loc["normal", "false_alarm_windows"], 2)
        self.assertEqual(report.loc["normal", "false_alarm_events"], 1)
        self.assertAlmostEqual(report.loc["normal", "emitted_quiet_hours"], 3 / 36_000)

    def test_reports_reject_non_binary_predictions_before_casting(self):
        windows = pd.DataFrame({"source": ["normal"], "label_any": [0]})

        with self.assertRaisesRegex(ValueError, "binary"):
            evaluate.window_report(windows, [0.5])
        with self.assertRaisesRegex(ValueError, "binary"):
            evaluate.event_report(pd.DataFrame(index=[0]), [0.5], 100)


if __name__ == "__main__":
    unittest.main()
