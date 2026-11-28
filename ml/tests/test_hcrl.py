import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import hcrl


def make_frames(times, dlcs=None):
    n = len(times)
    data = {
        "t_us": np.asarray(times, dtype=np.int64),
        "can_id": np.ones(n, dtype=np.int64),
        "dlc": np.asarray(dlcs if dlcs is not None else [1] * n, dtype=np.int64),
        "label": np.zeros(n, dtype=np.int8),
    }
    data.update({f"d{i}": np.full(n, 7 if i == 0 else 0, dtype=np.uint8) for i in range(8)})
    return pd.DataFrame(data)


class WindowFeatureTests(unittest.TestCase):
    def setUp(self):
        self.base_rate = pd.Series([60.0], index=pd.Index([1], dtype="int64"))

    def test_payload_comparison_resets_after_recording_gap(self):
        times = [0, 10_000, 20_000, 60_000, 70_000, 80_000,
                 200_000, 210_000, 220_000, 260_000, 270_000, 280_000]
        windows = hcrl.build_windows(make_frames(times), 50, self.base_rate, 100_000)

        self.assertEqual(len(windows), 2)
        for share in windows["same_payload_share"]:
            self.assertAlmostEqual(share, 2 / 3)

    def test_payload_comparison_includes_dlc(self):
        frames = make_frames([0, 10_000, 20_000, 60_000], [1, 2, 2, 2])
        windows = hcrl.build_windows(frames, 50, self.base_rate, 100_000)

        self.assertAlmostEqual(windows.iloc[0]["same_payload_share"], 1 / 3)

    def test_gap_features_have_defined_values_without_prior_frame(self):
        windows = hcrl.build_windows(
            make_frames([0, 100_000]), 100, self.base_rate, 150_000
        )

        self.assertEqual(windows.iloc[0]["gap_min_us"], 100_000)
        self.assertEqual(windows.iloc[0]["gap_std_us"], 0.0)

    def test_burst_at_exclusive_window_end_belongs_to_next_window(self):
        windows = pd.DataFrame({"t_start_us": [0, 50_000, 100_000]})
        bursts = pd.DataFrame({"start_us": [50_000], "end_us": [60_000]})

        result = hcrl.add_burst_id(windows, bursts, 50)

        self.assertEqual(result["burst_id"].tolist(), [-1, 0, -1])

    def test_empty_burst_table_assigns_no_bursts(self):
        windows = pd.DataFrame({"t_start_us": [0, 50_000]})
        bursts = pd.DataFrame(columns=["start_us", "end_us"])

        result = hcrl.add_burst_id(windows, bursts, 50)

        self.assertEqual(result["burst_id"].tolist(), [-1, -1])


if __name__ == "__main__":
    unittest.main()
