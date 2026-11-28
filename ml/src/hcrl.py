"""Shared helpers for the HCRL analysis (Person B).
All times are integer microseconds (t_us), relative to the first frame of the file."""
import numpy as np
import pandas as pd
from paths import PROCESSED_DIR

PROCESSED = PROCESSED_DIR
B = [f"d{i}" for i in range(8)]
ATTACKS = ["dos", "fuzzy", "gear", "rpm"]
FEATURES = ["n_frames", "n_unique_ids", "unknown_share", "max_id_share", "id_entropy",
            "gap_min_us", "gap_std_us", "same_payload_share", "rate_dev_rel"]


def load_std(name):
    """Load a processed file with unified column names and integer-µs timestamps."""
    df = pd.read_parquet(PROCESSED / f"{name}.parquet")
    if df.empty:
        raise ValueError(f"{name}: processed file contains no frames")
    df = df.rename(columns={f"byte_{i}": f"d{i}" for i in range(8)})
    df = df[["timestamp", "can_id", "dlc"] + B + ["label"]].copy()
    t = np.round(df["timestamp"].to_numpy() * 1e6).astype(np.int64)
    df["t_us"] = t - t[0]
    if not df["t_us"].is_monotonic_increasing:
        raise ValueError(f"{name}: timestamps are not sorted")
    return df


def find_bursts(df, max_gap_s=1.0):
    """A burst = injected (label 1) frames separated by less than max_gap_s."""
    t = df.loc[df["label"] == 1, "t_us"].to_numpy()
    if len(t) == 0:
        return pd.DataFrame({"burst_id": [], "start_us": [], "end_us": []})
    cut = np.where(np.diff(t) > max_gap_s * 1e6)[0]
    start = np.r_[t[0], t[cut + 1]]
    end = np.r_[t[cut], t[-1]]
    return pd.DataFrame({"burst_id": np.arange(len(start)), "start_us": start, "end_us": end})


def segment_ids(t_us, gap_us):
    """Segment number of each frame; a new segment starts after a gap longer than gap_us."""
    if len(t_us) == 0:
        return np.empty(0, dtype=np.int64)
    return np.r_[0, np.cumsum(np.diff(t_us) > gap_us)]


def make_baseline(normal_df, train_frac=0.6):
    """Expected frames/s per ID (index = whitelist) from the first train_frac of the normal file."""
    if normal_df.empty:
        raise ValueError("Cannot build a baseline from an empty normal recording")
    if not 0 < train_frac <= 1:
        raise ValueError("train_frac must be in (0, 1]")
    if not normal_df["t_us"].is_monotonic_increasing:
        raise ValueError("Normal recording timestamps must be sorted")
    cut = normal_df["t_us"].iloc[-1] * train_frac
    tr = normal_df[normal_df["t_us"] <= cut]
    dur_s = (tr["t_us"].iloc[-1] - tr["t_us"].iloc[0]) / 1e6
    if dur_s <= 0:
        raise ValueError("Training portion of the normal recording has zero duration")
    rate = tr["can_id"].astype(np.int64).value_counts() / dur_s
    rate.name = "rate_hz"
    return rate


def build_windows(df, W_ms, base_rate, gap_us=100_000):
    """One row per complete, non-empty window. Reference implementation for the ESP32."""
    if df.empty:
        raise ValueError("Cannot build windows from an empty recording")
    if W_ms <= 0 or int(W_ms) != W_ms:
        raise ValueError("W_ms must be a positive integer")
    if gap_us <= 0:
        raise ValueError("gap_us must be positive")
    if not df["t_us"].is_monotonic_increasing:
        raise ValueError("Frame timestamps must be sorted")
    if base_rate.empty or not np.isfinite(base_rate.to_numpy(dtype=float)).all():
        raise ValueError("Baseline rates must be non-empty and finite")
    if (base_rate <= 0).any():
        raise ValueError("Baseline rates must be positive")

    W = int(W_ms * 1000)
    df = df.reset_index(drop=True)
    n = len(df)
    t = df["t_us"].to_numpy()
    cid = df["can_id"].to_numpy().astype(np.int64)
    lab = df["label"].to_numpy().astype(np.int32)

    # windows never cross a recording gap; the last (incomplete) window of a segment is dropped
    seg = segment_ids(t, gap_us)
    seg_first = pd.Series(t).groupby(seg).min()
    seg_min = pd.Series(t).groupby(seg).transform("min").to_numpy()
    w = (t - seg_min) // W
    w_max = pd.Series(w).groupby(seg).transform("max").to_numpy()
    keep = w < w_max
    if not keep.any():
        raise ValueError("Recording contains no complete windows")

    # per-frame quantities, computed BEFORE dropping anything
    gap = np.r_[np.nan, np.diff(t)].astype(float)             # µs since the previous frame (any ID)
    gap[np.r_[True, seg[1:] != seg[:-1]]] = np.nan            # first frame of a segment: no gap

    dlc = df["dlc"].to_numpy().astype(np.int64)
    payload = np.zeros(n, dtype=np.uint64)                    # 8 bytes packed in one exact integer
    for i, c in enumerate(B):
        payload |= df[c].to_numpy().astype(np.uint64) << np.uint64(8 * i)
    order = np.argsort(cid, kind="stable")                    # keeps time order inside each ID
    ps, cs = payload[order], cid[order]
    ds, ss = dlc[order], seg[order]
    same_sorted = np.r_[
        False,
        (ps[1:] == ps[:-1])
        & (cs[1:] == cs[:-1])
        & (ds[1:] == ds[:-1])
        & (ss[1:] == ss[:-1]),
    ]
    same = np.empty(n, dtype=bool)
    same[order] = same_sorted                                 # payload equals previous frame of same ID

    unknown = ~np.isin(cid, base_rate.index.to_numpy())

    d = pd.DataFrame({"seg": seg[keep], "w": w[keep], "cid": cid[keep], "lab": lab[keep],
                      "gap": gap[keep], "unknown": unknown[keep], "same": same[keep]})
    g = d.groupby(["seg", "w"])
    out = pd.DataFrame({
        "n_frames": g.size(),
        "n_T": g["lab"].sum(),
        "n_unique_ids": g["cid"].nunique(),
        "n_unknown": g["unknown"].sum(),
        "gap_min_us": g["gap"].min(),
        "gap_std_us": g["gap"].std(ddof=0),
        "same_payload_share": g["same"].mean(),
    })
    out["gap_min_us"] = out["gap_min_us"].fillna(W)
    out["gap_std_us"] = out["gap_std_us"].fillna(0.0)

    # per-(window, ID) counts -> max share, entropy, deviation from expected rates
    c = d.groupby(["seg", "w", "cid"]).size().rename("c").reset_index()
    c = c.merge(out["n_frames"].rename("n").reset_index(), on=["seg", "w"])
    c["E"] = base_rate.reindex(c["cid"]).fillna(0.0).to_numpy() * (W / 1e6)
    p = c["c"] / c["n"]
    c["plogp"] = -p * np.log2(p)
    c["dev"] = np.abs(c["c"] - c["E"]) - c["E"]
    h = c.groupby(["seg", "w"])
    out["max_id_count"] = h["c"].max()
    out["id_entropy"] = h["plogp"].sum()
    E_all = base_rate.sum() * W / 1e6                         # expected frames per window, all known IDs
    out["rate_dev_rel"] = (h["dev"].sum() + E_all) / E_all    # sum_id |count-E| / E_all (absent IDs add E)

    out = out.reset_index()
    out["unknown_share"] = out["n_unknown"] / out["n_frames"]
    out["max_id_share"] = out["max_id_count"] / out["n_frames"]
    out["t_start_us"] = seg_first.loc[out["seg"].to_numpy()].to_numpy() + out["w"].to_numpy() * W
    out["W_ms"] = W_ms
    out["label_any"] = (out["n_T"] >= 1).astype(np.int8)                          # rule A
    out["label_half"] = (out["n_T"] >= 0.5 * out["n_frames"]).astype(np.int8)     # rule B
    return out


def add_burst_id(win, bursts, W_ms):
    """burst_id of the burst that overlaps each window (-1 if none)."""
    W = int(W_ms * 1000)
    if bursts.empty:
        win["burst_id"] = -1
        return win

    s = bursts["start_us"].to_numpy(); e = bursts["end_us"].to_numpy()
    ts = win["t_start_us"].to_numpy()
    i = np.searchsorted(s, ts + W, side="left") - 1
    ok = (i >= 0) & (e[np.clip(i, 0, None)] >= ts)
    win["burst_id"] = np.where(ok, i, -1)
    return win


def excerpt(df, start_s, length_s):
    """A contiguous slice of frames, time rebased so the first frame is at t_us = 0."""
    if start_s < 0 or length_s <= 0:
        raise ValueError("start_s must be non-negative and length_s must be positive")
    lo, hi = start_s * 1e6, (start_s + length_s) * 1e6
    e = df[(df["t_us"] >= lo) & (df["t_us"] < hi)].copy()
    if e.empty:
        raise ValueError("Requested excerpt contains no frames")
    e["t_us"] = e["t_us"] - e["t_us"].iloc[0]
    return e.reset_index(drop=True)