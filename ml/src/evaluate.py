import numpy as np, pandas as pd

def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 4), round(c + h, 4))

def window_report(d, pred):
    d = d.assign(pred=pred); rows = []
    for s, g in d.groupby("source"):
        y, p = g.label_any.to_numpy(), g.pred.to_numpy()
        n0, fp = int((y == 0).sum()), int(p[y == 0].sum())
        r = {"source": s, "windows": len(g), "FP": fp, "FPR": round(fp / max(n0, 1), 5),
             "FPR_95ci": wilson(fp, n0)}
        if (y == 1).any():
            n1, tp = int((y == 1).sum()), int(p[y == 1].sum())
            r.update({"attack_windows": n1, "recall": round(tp / n1, 5), "recall_95ci": wilson(tp, n1),
                      "precision": round(tp / max(int(p.sum()), 1), 5)})
        rows.append(r)
    return pd.DataFrame(rows).set_index("source")

def smooth_2of3(p):
    p = p.astype(int)
    return ((p + np.r_[0, p[:-1]] + np.r_[0, 0, p[:-2]]) >= 2).astype(int)

def event_report(d, pred, W_ms):
    W = int(W_ms * 1000)
    d = d.assign(pred=pred).sort_values(["source", "seg", "t_start_us"]).copy()
    d["alarm"] = d.groupby(["source", "seg"])["pred"].transform(
        lambda x: pd.Series(smooth_2of3(x.to_numpy()), index=x.index))
    rows = []
    for s, g in d.groupby("source"):
        quiet = g[g.burst_id < 0]
        hours = len(quiet) * W_ms / 1000 / 3600
        r = {"source": s, "quiet_windows": len(quiet), "false_alarm_windows": int(quiet.alarm.sum()),
             "false_alarms_per_hour": round(quiet.alarm.sum() / hours, 2) if hours > 0 else np.nan}
        if (g.burst_id >= 0).any():
            delays, hit, nb = [], 0, 0
            for _, b in g[g.burst_id >= 0].groupby("burst_id"):
                t0 = b.loc[b.n_T > 0, "t_start_us"].min()
                if np.isnan(t0):
                    continue
                nb += 1
                h = b[(b.alarm == 1) & (b.t_start_us >= t0)]
                if len(h):
                    hit += 1
                    delays.append((h.t_start_us.min() + W - t0) / 1000)
            r.update({"bursts": nb, "detected": hit,
                      "delay_ms_median": np.median(delays) if delays else np.nan,
                      "delay_ms_p95": np.percentile(delays, 95) if delays else np.nan,
                      "delay_ms_max": max(delays) if delays else np.nan})
        rows.append(r)
    return pd.DataFrame(rows).set_index("source")