"""Detection-delay analysis from a logic-analyzer CSV export.

Delay = time from the attacker's GPIO rising edge (raised BEFORE the first malicious frame)
to the first relay-pin edge that follows it and precedes the next attacker edge.
"""
import numpy as np
import pandas as pd


def _binarize(series, name):
    """Turn a channel into 0/1. Works for 0/1 exports and for analog voltage exports."""
    v = pd.to_numeric(series, errors="raise").to_numpy(dtype=float)
    lo, hi = np.nanmin(v), np.nanmax(v)
    if hi - lo < 1e-9:
        raise ValueError(f"channel {name!r} never changes; check the wiring or the column name")
    return (v > (lo + hi) / 2).astype(np.int8)


def edges(df, col, rising=True, time_col="Time [s]"):
    """Times of the rising (or falling) edges of one channel."""
    x = _binarize(df[col], col)
    step = np.diff(x)
    idx = np.where(step == (1 if rising else -1))[0] + 1
    return df[time_col].to_numpy(dtype=float)[idx]


def delays(csv, attacker_col, relay_col, relay_rising=True, timeout_s=3.0,
           time_col="Time [s]"):
    """One row per attacker edge: detected or not, and the delay in milliseconds."""
    df = pd.read_csv(csv)
    df.columns = [c.strip() for c in df.columns]
    for c in (time_col, attacker_col, relay_col):
        if c not in df.columns:
            raise ValueError(f"column {c!r} not found; columns are {list(df.columns)}")
    a = edges(df, attacker_col, True, time_col)
    r = edges(df, relay_col, relay_rising, time_col)
    out = []
    for i, t0 in enumerate(a):
        end = t0 + timeout_s
        if i + 1 < len(a):
            end = min(end, a[i + 1])          # never borrow the next trial's relay edge
        h = r[(r >= t0) & (r < end)]
        out.append({"t_attack_s": t0, "detected": len(h) > 0,
                    "delay_ms": (h[0] - t0) * 1000 if len(h) else np.nan})
    return pd.DataFrame(out, columns=["t_attack_s", "detected", "delay_ms"])


def _wilson_upper(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c + h


def summarize(d):
    n = len(d)
    if n == 0:
        raise ValueError("no attacker edges found; check the attacker column and the capture")
    k = int(d["detected"].sum())
    x = d["delay_ms"].dropna()
    miss_upper = 3 / n if k == n else _wilson_upper(n - k, n)   # rule of three when no misses
    return {"trials": n, "detected": k,
            "miss_rate_upper95": round(float(miss_upper), 3),
            "delay_ms_median": round(x.median(), 1) if len(x) else np.nan,
            "delay_ms_p95": round(x.quantile(.95), 1) if len(x) else np.nan,
            "delay_ms_max": round(x.max(), 1) if len(x) else np.nan}