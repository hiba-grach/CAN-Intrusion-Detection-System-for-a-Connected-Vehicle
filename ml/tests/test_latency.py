import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import latency


def capture(att_levels, relay_levels, step=0.01):
    t = np.arange(len(att_levels)) * step
    return pd.DataFrame({"Time [s]": t, "ATT": att_levels, "RELAY": relay_levels})


class LatencyTests(unittest.TestCase):
    def run_delays(self, df, **kw):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "c.csv"
            df.to_csv(p, index=False)
            return latency.delays(p, "ATT", "RELAY", **kw)

    def test_delay_is_measured_between_edges(self):
        att = [0] * 10 + [1] * 5 + [0] * 85
        rel = [0] * 40 + [1] * 60                      # relay rises 0.30 s after attacker
        d = self.run_delays(capture(att, rel))
        self.assertTrue(d.loc[0, "detected"])
        self.assertAlmostEqual(d.loc[0, "delay_ms"], 300.0, places=3)

    def test_analog_voltage_levels_are_handled(self):
        att = [0.0] * 10 + [3.3] * 5 + [0.0] * 85
        rel = [0.0] * 40 + [3.3] * 60
        d = self.run_delays(capture(att, rel))
        self.assertAlmostEqual(d.loc[0, "delay_ms"], 300.0, places=3)

    def test_active_low_relay(self):
        att = [0] * 10 + [1] * 5 + [0] * 85
        rel = [1] * 40 + [0] * 60
        d = self.run_delays(capture(att, rel), relay_rising=False)
        self.assertAlmostEqual(d.loc[0, "delay_ms"], 300.0, places=3)

    def test_relay_edge_is_not_shared_between_trials(self):
        att = [0] * 10 + [1] * 5 + [0] * 20 + [1] * 5 + [0] * 60   # attacker edges 0.25 s apart
        rel = [0] * 60 + [1] * 40                                   # one relay edge after the 2nd
        d = self.run_delays(capture(att, rel), timeout_s=3.0)
        self.assertFalse(d.loc[0, "detected"])
        self.assertTrue(d.loc[1, "detected"])

    def test_summary_uses_rule_of_three_when_all_detected(self):
        d = pd.DataFrame({"detected": [True] * 20, "delay_ms": np.linspace(250, 450, 20)})
        s = latency.summarize(d)
        self.assertEqual(s["detected"], 20)
        self.assertAlmostEqual(s["miss_rate_upper95"], 0.15)

    def test_empty_capture_gives_clear_error(self):
        with self.assertRaisesRegex(ValueError, "no attacker edges"):
            latency.summarize(pd.DataFrame(columns=["detected", "delay_ms"]))

    def test_constant_channel_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "never changes"):
            self.run_delays(capture([0] * 50, [0] * 50))


if __name__ == "__main__":
    unittest.main()