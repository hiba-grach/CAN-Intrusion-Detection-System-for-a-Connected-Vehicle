import numpy as np, pandas as pd, joblib, json
from pathlib import Path
import hcrl, bench, evaluate

def export_replay_and_golden(run_csv, W, base, clf, feats, out_dir, gap_us=500_000):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    fr, bursts, info = bench.load_run(run_csv)            # marker frames removed, labels from intervals
    name = Path(run_csv).stem
    # 1. what the board will be fed: frames only, integer microseconds, no labels
    fr[["t_us", "can_id", "dlc"] + hcrl.B].to_csv(out_dir / f"{name}_replay.csv", index=False)
    # 2. what the board must answer
    w = hcrl.build_windows(fr, W, base, gap_us).fillna({"gap_min_us": W * 1000, "gap_std_us": 0.0})
    w["pred"] = clf.predict(w[feats])
    w["alarm"] = evaluate.smooth_2of3(w["pred"].to_numpy())
    w[["w"] + hcrl.FEATURES + ["pred", "alarm"]].round(6).to_csv(out_dir / f"{name}_golden.csv", index=False)
    return len(fr), len(w)