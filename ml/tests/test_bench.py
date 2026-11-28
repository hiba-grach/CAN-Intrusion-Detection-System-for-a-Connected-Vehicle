import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import bench
import synth_bench


def run_frame(t_us, can_id, d0=0, d1=0):
    return {
        "t_us": t_us,
        "can_id": can_id,
        "dlc": 8,
        "d0": d0,
        "d1": d1,
        **{f"d{i}": 0 for i in range(2, 8)},
    }


class BenchLoaderTests(unittest.TestCase):
    def write_run(self, folder, dropped_frames=0):
        path = folder / "S1_dos_max_01.csv"
        rows = [
            run_frame(1_000, 0x100),
            run_frame(1_500, bench.MARKER_ID, 1, 1),
            run_frame(2_000, 0x100),
            run_frame(3_000, 0x100),
            run_frame(3_500, bench.MARKER_ID, 1, 0),
            run_frame(4_000, 0x100),
        ]
        pd.DataFrame(rows).to_csv(path, index=False)
        path.with_suffix(".json").write_text(
            json.dumps({"dropped_frames": dropped_frames}), encoding="utf-8"
        )
        return path

    def test_valid_marker_pair_labels_attack_interval(self):
        with tempfile.TemporaryDirectory() as temp:
            path = self.write_run(Path(temp))

            frames, bursts, _ = bench.load_run(path)

        self.assertEqual(len(bursts), 1)
        self.assertEqual(frames["label"].tolist(), [0, 1, 1, 0])

    def test_nonzero_dropped_frame_count_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = self.write_run(Path(temp), dropped_frames=1)

            with self.assertRaisesRegex(ValueError, "dropped frames"):
                bench.load_run(path)

    def test_boolean_drop_count_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = self.write_run(Path(temp))
            path.with_suffix(".json").write_text(
                json.dumps({"dropped_frames": False}), encoding="utf-8"
            )

            with self.assertRaisesRegex(ValueError, "non-negative integer"):
                bench.load_run(path)

    def test_fractional_timestamp_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = self.write_run(Path(temp))
            lines = path.read_text(encoding="utf-8").splitlines()
            first_frame = lines[1].split(",")
            first_frame[0] = "1000.5"
            lines[1] = ",".join(first_frame)
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "integer microseconds"):
                bench.load_run(path)

    def test_synthetic_fuzzy_traffic_does_not_collide_with_marker_id(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "S1_fuzzy_high_01.csv"
            synth_bench.make_run(path, "fuzzy", "high", cycles=1, quiet=1, atk=5, seed=0)

            frames, bursts, _ = bench.load_run(path)

        self.assertEqual(len(bursts), 1)
        self.assertNotIn(bench.MARKER_ID, frames["can_id"].tolist())

    def test_segment_ids_remain_unique_across_long_recordings(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            timestamps = []
            for segment in range(1002):
                start = segment * 700_000 + 1_000
                timestamps.extend((start, start + 100_000))
            for session in ("S1", "S2"):
                path = folder / f"{session}_normal_none_01.csv"
                pd.DataFrame([
                    run_frame(timestamp, 0x100)
                    for timestamp in timestamps
                ]).assign(t_us=timestamps).to_csv(path, index=False)
                path.with_suffix(".json").write_text(
                    json.dumps({"dropped_frames": 0}), encoding="utf-8"
                )

            with patch.object(bench, "BENCH", folder):
                baseline = pd.Series([1.0], index=pd.Index([0x100], dtype="int64"))
                windows = bench.build_dataset(100, baseline)

        self.assertFalse(windows.duplicated(["seg", "w"]).any())
        self.assertEqual(windows["seg"].nunique(), 2004)


if __name__ == "__main__":
    unittest.main()
