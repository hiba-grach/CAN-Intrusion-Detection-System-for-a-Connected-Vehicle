import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dataset_io import ATTACK_COLS, clean_attack_chunk, extract_attack_flags, load_normal_file


def attack_chunk(rows):
    return pd.DataFrame(rows, columns=ATTACK_COLS, dtype=object)


class AttackLoaderTests(unittest.TestCase):
    def test_flag_extraction_uses_dlc_to_choose_flag_column(self):
        chunk = attack_chunk([
            ["1.0", "0316", "2", "01", "00", "T", None, None, None, None, None, None],
            ["2.0", "05f0", "8", "01", "02", "03", "04", "05", "06", "07", "08", "R"],
        ])

        flags = extract_attack_flags(chunk, pd.to_numeric(chunk["dlc"]))

        self.assertEqual(flags.tolist(), ["T", "R"])

    def test_flag_is_recovered_from_dlc_position_without_horizontal_fill(self):
        chunk = attack_chunk([
            ["1.0", "0316", "2", "01", "00", "T", None, None, None, None, None, None],
            ["2.0", "05f0", "8", "01", "02", "03", "04", "05", "06", "07", "08", "R"],
            ["3.0", "0001", "0", "R", None, None, None, None, None, None, None, None],
        ])

        result = clean_attack_chunk(chunk)

        self.assertEqual(result["label"].tolist(), [1, 0, 0])
        self.assertEqual(result["can_id"].tolist(), [0x316, 0x5F0, 1])
        self.assertEqual(result.loc[0, ["d0", "d1"]].tolist(), [1, 0])
        self.assertEqual(result.loc[0, [f"d{i}" for i in range(2, 8)]].tolist(), [0] * 6)
        self.assertEqual(result.loc[2, "dlc"], 0)

    def test_invalid_dlc_and_flag_are_rejected(self):
        bad_dlc = attack_chunk([
            ["1.0", "0001", "9", "00", "00", "00", "00", "00", "00", "00", "00", "R"]
        ])
        with self.assertRaisesRegex(ValueError, "DLC"):
            clean_attack_chunk(bad_dlc)

        bad_flag = attack_chunk([
            ["1.0", "0001", "1", "00", "X", None, None, None, None, None, None, None]
        ])
        with self.assertRaisesRegex(ValueError, "flag"):
            clean_attack_chunk(bad_flag)


class NormalLoaderTests(unittest.TestCase):
    def test_only_terminal_timestamp_line_is_accepted_as_trailer(self):
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "normal.txt"
            path.write_text(
                "Timestamp: 1.0 ID: 0316 000 DLC: 2 01 02\n"
                "Timestamp: 2.0\n",
                encoding="utf-8",
            )
            frame = load_normal_file(path)

        self.assertEqual(len(frame), 1)
        self.assertEqual(frame.attrs["loader_report"]["accepted_terminal_timestamp_lines"], 1)

    def test_malformed_nonterminal_line_is_rejected(self):
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "normal.txt"
            path.write_text(
                "Timestamp: 1.0\n"
                "Timestamp: 2.0 ID: 0316 000 DLC: 1 01\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "malformed rows"):
                load_normal_file(path)


if __name__ == "__main__":
    unittest.main()
