import numpy as np, pandas as pd

def edges(df, col, rising=True):
    x = df[col].to_numpy().astype(int)
    d = np.diff(x)
    i = np.where(d == (1 if rising else -1))[0] + 1
    return df["Time [s]"].to_numpy()[i]

def delays(csv, attacker_col, relay_col, relay_rising=True, timeout_s=3.0):
    df = pd.read_csv(csv)
    a = edges(df, attacker_col, True)
    r = edges(df, relay_col, relay_rising)
    out = []
    for t0 in a:
        h = r[(r >= t0) & (r <= t0 + timeout_s)]
        out.append({"t_attack_s": t0, "detected": len(h) > 0,
                    "delay_ms": (h[0] - t0) * 1000 if len(h) else np.nan})
    return pd.DataFrame(out)

def summarize(d):
    n, k = len(d), int(d["detected"].sum()); x = d["delay_ms"].dropna()
    return {"trials": n, "detected": k,
            "delay_ms_median": round(x.median(), 1) if len(x) else np.nan,
            "delay_ms_p95": round(x.quantile(.95), 1) if len(x) else np.nan,
            "delay_ms_max": round(x.max(), 1) if len(x) else np.nan}