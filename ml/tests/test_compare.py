import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from compare import compare_features


class CompareFeaturesTests(unittest.TestCase):
    def write_csv(self, directory, name, rows):
        path = Path(directory) / name
        pd.DataFrame(rows).to_csv(path, index=False)
        return path

    def test_segment_column_must_be_present_in_both_files(self):
        with tempfile.TemporaryDirectory() as temp:
            expected = self.write_csv(temp, "expected.csv", [{"seg": 0, "w": 0, "feature": 1.0}])
            board = self.write_csv(temp, "board.csv", [{"w": 0, "feature": 1.0}])

            with self.assertRaisesRegex(ValueError, "segment column"):
                compare_features(expected, board, ["feature"])

    def test_alignment_uses_segment_and_window_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            expected = self.write_csv(temp, "expected.csv", [
                {"seg": 0, "w": 0, "feature": 1.0},
                {"seg": 1, "w": 0, "feature": 2.0},
            ])
            board = self.write_csv(temp, "board.csv", [
                {"seg": 0, "w": 0, "feature": 1.0},
                {"seg": 2, "w": 0, "feature": 3.0},
            ])

            result = compare_features(expected, board, ["feature"])

        self.assertEqual(result.loc["feature", "missing_windows"], 1)
        self.assertEqual(result.loc["feature", "extra_windows"], 1)
        self.assertFalse(result.loc["feature", "alignment_ok"])


if __name__ == "__main__":
    unittest.main()
