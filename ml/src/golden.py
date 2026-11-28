from pathlib import Path
import hcrl, bench, evaluate

def export_replay_and_golden(run_csv, W, base, clf, feats, out_dir, gap_us=500_000):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    fr, _, _ = bench.load_run(run_csv)
    name = Path(run_csv).stem
    # 1. what the board will be fed: frames only, integer microseconds, no labels
    fr[["t_us", "can_id", "dlc"] + hcrl.B].to_csv(out_dir / f"{name}_replay.csv", index=False)
    # 2. what the board must answer
    w = hcrl.build_windows(fr, W, base, gap_us)
    w["pred"] = clf.predict(w[feats])
    w["alarm"] = 0
    for _, indices in w.groupby("seg", sort=False).groups.items():
        group = w.loc[indices]
        w.loc[indices, "alarm"] = evaluate.smooth_2of3(
            group["pred"].to_numpy(), group["w"].to_numpy()
        )
    w[["seg", "w"] + hcrl.FEATURES + ["pred", "alarm"]].round(6).to_csv(
        out_dir / f"{name}_golden.csv", index=False
    )
    return len(fr), len(w)