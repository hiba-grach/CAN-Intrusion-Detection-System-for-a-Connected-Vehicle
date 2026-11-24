"""Loader for bench recordings (same layout as hcrl.load_std output)."""
import json, re
import numpy as np, pandas as pd
from pathlib import Path
import hcrl

BENCH = Path(__file__).resolve().parents[1] / "data" / "bench"
MARKER_ID = 0x7F0
NOMINAL_US = {0x100: 20_000, 0x200: 50_000}          # edit from contracts.md
SESSION_SPLIT = {"S1": "train", "S2": "val", "S3": "test"}
NAME = re.compile(r"^(S\d)_([a-z]+)_([a-z0-9]+)_(\d+)\.csv$")


def load_run(path):
    path = Path(path)
    m = NAME.match(path.name)
    if not m:
        raise ValueError(f"bad file name: {path.name}")
    session, typ, inten, _ = m.groups()
    df = pd.read_csv(path)
    need = ["t_us", "can_id", "dlc"] + hcrl.B
    miss = [c for c in need if c not in df.columns]
    if miss:
        raise ValueError(f"{path.name}: missing columns {miss}")
    if not df["t_us"].is_monotonic_increasing:
        raise ValueError(f"{path.name}: timestamps not sorted")

    mk = (df["can_id"] == MARKER_ID).to_numpy()
    marks, fr = df[mk], df[~mk].reset_index(drop=True)
    t0 = int(fr["t_us"].iloc[0])
    fr["t_us"] = (fr["t_us"] - t0).astype(np.int64)
    t = fr["t_us"].to_numpy()

    iv, start = [], None
    for tm, flag in zip((marks["t_us"] - t0).to_numpy(), marks["d1"].to_numpy()):
        if flag == 1:
            if start is not None:
                raise ValueError(f"{path.name}: two start markers in a row")
            start = tm
        elif flag == 0:
            if start is None:
                raise ValueError(f"{path.name}: end marker without start")
            iv.append((start, tm)); start = None
    if start is not None:
        raise ValueError(f"{path.name}: start marker without end")
    if (typ == "normal") != (len(iv) == 0):
        raise ValueError(f"{path.name}: type '{typ}' does not match {len(iv)} marker pairs")

    lab = np.zeros(len(fr), np.int8)
    for s, e in iv:
        lab[np.searchsorted(t, s, "left"):np.searchsorted(t, e, "right")] = 1
    fr["label"] = lab                      # 1 = frame inside an attack interval
    bursts = pd.DataFrame({"burst_id": np.arange(len(iv)),
                           "start_us": [s for s, _ in iv], "end_us": [e for _, e in iv]})
    jp = path.with_suffix(".json")
    info = json.loads(jp.read_text()) if jp.exists() else {}
    info.update(name=path.stem, session=session, type=typ, intensity=inten)
    return fr[["can_id", "dlc"] + hcrl.B + ["t_us", "label"]], bursts, info


def qc(fr, bursts, info):
    t = fr["t_us"].to_numpy(); cid = fr["can_id"].to_numpy()
    out = {"run": info["name"], "frames": len(fr), "duration_s": round(t[-1] / 1e6, 1),
           "dropped": info.get("dropped_frames", "n/a"),
           "max_gap_ms": round(np.diff(t).max() / 1000, 1), "bursts": len(bursts)}
    for c, nominal in NOMINAL_US.items():
        g = np.diff(t[cid == c])
        out[f"{c:x}_median_us"] = float(np.median(g)) if len(g) else np.nan
    bad = sum(int(((fr["dlc"] <= j) & (fr[f"d{j}"] != 0)).sum()) for j in range(8))
    out["nonzero_padding"] = bad
    return out


def baseline_from_runs(frames_list):
    cnt, dur = pd.Series(dtype=float), 0.0
    for fr in frames_list:
        cnt = cnt.add(fr["can_id"].value_counts(), fill_value=0)
        dur += (fr["t_us"].iloc[-1] - fr["t_us"].iloc[0]) / 1e6
    rate = cnt / dur
    rate.index = rate.index.astype(np.int64); rate.name = "rate_hz"
    return rate


def build_dataset(W_ms, base, gap_us=500_000):
    parts, off = [], 0
    for k, p in enumerate(sorted(BENCH.glob("S*.csv"))):
        fr, bursts, info = load_run(p)
        w = hcrl.build_windows(fr, W_ms, base, gap_us)
        if len(bursts):
            w = hcrl.add_burst_id(w, bursts, W_ms)
            w["burst_id"] = np.where(w["burst_id"] >= 0, w["burst_id"] + off, -1)
        else:
            w["burst_id"] = -1
        off += len(bursts)
        w["seg"] = k * 1000 + w["seg"]
        w["session"] = info["session"]; w["split"] = SESSION_SPLIT[info["session"]]
        w["source"] = info["type"] if info["type"] == "normal" else f'{info["type"]}_{info["intensity"]}'
        w["run"] = p.stem
        parts.append(w)
    return pd.concat(parts, ignore_index=True)