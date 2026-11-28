import numpy as np, pandas as pd

def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 4), round(c + h, 4))

def window_report(d, pred):
    pred = np.asarray(pred)
    if len(pred) != len(d):
        raise ValueError("Prediction count must match the number of windows")
    if not np.isin(pred, [0, 1]).all():
        raise ValueError("Window predictions must be binary")
    pred = pred.astype(np.int8)
    d = d.assign(pred=pred); rows = []
    for s, g in d.groupby("source"):
        y, p = g.label_any.to_numpy(), g.pred.to_numpy()
        n0, fp = int((y == 0).sum()), int(p[y == 0].sum())
        fpr = round(fp / n0, 5) if n0 else np.nan
        r = {"source": s, "windows": len(g), "FP": fp, "FPR": fpr,
             "FPR_on_label0": fpr,
             "FPR_95ci": wilson(fp, n0)}
        if (y == 1).any():
            n1, tp = int((y == 1).sum()), int(p[y == 1].sum())
            r.update({"attack_windows": n1, "recall": round(tp / n1, 5), "recall_95ci": wilson(tp, n1),
                      "precision": round(tp / max(int(p.sum()), 1), 5)})
        rows.append(r)
    return pd.DataFrame(rows).set_index("source")

def smooth_2of3(p, window_ids=None):
    """Apply a 2-of-3 rule; skipped window IDs count as negative decisions."""
    p = np.asarray(p)
    if not np.isin(p, [0, 1]).all():
        raise ValueError("Smoother input must contain only binary predictions")
    p = p.astype(np.int8)
    if window_ids is None:
        window_ids = np.arange(len(p), dtype=np.int64)
    else:
        window_ids = np.asarray(window_ids)
        if len(window_ids) != len(p):
            raise ValueError("window_ids must match the prediction count")
        if len(window_ids) > 1 and np.any(np.diff(window_ids) <= 0):
            raise ValueError("window_ids must be strictly increasing")

    alarm = np.zeros(len(p), dtype=np.int8)
    for i in range(len(p)):
        votes = int(p[i])
        if i >= 1 and window_ids[i] - window_ids[i - 1] == 1:
            votes += int(p[i - 1])
        if i >= 2 and window_ids[i] - window_ids[i - 2] == 2:
            votes += int(p[i - 2])
        alarm[i] = int(votes >= 2)
    return alarm

def event_report(d, pred, W_ms):
    W = int(W_ms * 1000)
    pred = np.asarray(pred)
    if len(pred) != len(d):
        raise ValueError("Prediction count must match the number of windows")
    if not np.isin(pred, [0, 1]).all():
        raise ValueError("Window predictions must be binary")
    pred = pred.astype(np.int8)
    required = {"source", "seg", "w", "t_start_us", "burst_id", "n_T"}
    missing = required.difference(d.columns)
    if missing:
        raise ValueError(f"Event report is missing columns: {sorted(missing)}")
    if W_ms <= 0:
        raise ValueError("W_ms must be positive")

    d = d.assign(pred=pred).sort_values(["source", "seg", "w"]).copy()
    d["alarm"] = 0
    for _, indices in d.groupby(["source", "seg"], sort=False).groups.items():
        group = d.loc[indices]
        d.loc[indices, "alarm"] = smooth_2of3(
            group["pred"].to_numpy(), group["w"].to_numpy()
        )
    prior_alarm = d.groupby(["source", "seg"], sort=False)["alarm"].shift(fill_value=0)
    d["alarm_start"] = d["alarm"].eq(1) & prior_alarm.eq(0)

    rows = []
    for s, g in d.groupby("source"):
        quiet = g[g.burst_id < 0]
        emitted_quiet_hours = len(quiet) * W_ms / 3_600_000
        false_alarm_windows = int(quiet.alarm.sum())
        false_alarm_events = int(quiet.alarm_start.sum())
        window_rate = (
            round(false_alarm_windows / emitted_quiet_hours, 2)
            if emitted_quiet_hours > 0 else np.nan
        )
        event_rate = (
            round(false_alarm_events / emitted_quiet_hours, 2)
            if emitted_quiet_hours > 0 else np.nan
        )
        r = {
            "source": s,
            "quiet_windows": len(quiet),
            "emitted_quiet_hours": emitted_quiet_hours,
            "false_alarm_windows": false_alarm_windows,
            "false_alarm_events": false_alarm_events,
            "false_alarm_windows_per_emitted_quiet_hour": window_rate,
            "false_alarm_events_per_emitted_quiet_hour": event_rate,
            "false_alarms_per_hour": window_rate,
        }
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