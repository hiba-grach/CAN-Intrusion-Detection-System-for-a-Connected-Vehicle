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
    path = Path(path).resolve()
    m = NAME.match(path.name)
    if not m:
        raise ValueError(f"bad file name: {path.name}")
    session, typ, inten, _ = m.groups()
    if session not in SESSION_SPLIT:
        raise ValueError(f"{path.name}: unsupported session {session!r}")
    if typ not in {"normal", "dos", "fuzzy", "spoof"}:
        raise ValueError(f"{path.name}: unsupported run type {typ!r}")
    if not path.is_file():
        raise FileNotFoundError(f"Bench recording not found: {path}")

    df = pd.read_csv(path)
    need = ["t_us", "can_id", "dlc"] + hcrl.B
    miss = [c for c in need if c not in df.columns]
    if miss:
        raise ValueError(f"{path.name}: missing columns {miss}")
    if df.empty:
        raise ValueError(f"{path.name}: recording contains no frames")
    for column in need:
        df[column] = pd.to_numeric(df[column], errors="raise")
    if not np.isfinite(df[need].to_numpy(dtype=float)).all():
        raise ValueError(f"{path.name}: required fields must be finite")
    if ((df["can_id"] < 0) | (df["can_id"] > 0x7FF) | (df["can_id"] % 1 != 0)).any():
        raise ValueError(f"{path.name}: CAN IDs must be integer standard IDs in 0..0x7FF")
    if ((df["dlc"] < 0) | (df["dlc"] > 8) | (df["dlc"] % 1 != 0)).any():
        raise ValueError(f"{path.name}: DLC values must be integers in 0..8")
    for column in hcrl.B:
        if ((df[column] < 0) | (df[column] > 255) | (df[column] % 1 != 0)).any():
            raise ValueError(f"{path.name}: {column} values must be integer bytes in 0..255")
    if not df["t_us"].is_monotonic_increasing:
        raise ValueError(f"{path.name}: timestamps not sorted")
    if (df["t_us"] % 1 != 0).any():
        raise ValueError(f"{path.name}: timestamps must be integer microseconds")
    invalid_padding = sum(
        int(((df["dlc"] <= j) & (df[f"d{j}"] != 0)).sum())
        for j in range(8)
    )
    if invalid_padding:
        raise ValueError(f"{path.name}: {invalid_padding} non-zero bytes beyond DLC")

    marks = df[df["can_id"] == MARKER_ID].copy()
    fr = df[df["can_id"] != MARKER_ID].copy().reset_index(drop=True)
    if fr.empty:
        raise ValueError(f"{path.name}: no non-marker CAN frames")
    t0 = int(df["t_us"].iloc[0])
    fr["t_us"] = (fr["t_us"] - t0).astype(np.int64)
    t = fr["t_us"].to_numpy()

    expected_code = {"dos": 1, "fuzzy": 2, "spoof": 3}.get(typ)
    if typ == "normal" and not marks.empty:
        raise ValueError(f"{path.name}: normal recording must not contain attack markers")
    if typ != "normal" and marks.empty:
        raise ValueError(f"{path.name}: attack recording has no markers")
    if not marks.empty:
        if not marks["dlc"].eq(8).all():
            raise ValueError(f"{path.name}: markers must have DLC 8")
        if not marks["d0"].eq(expected_code).all():
            raise ValueError(f"{path.name}: marker attack code does not match run type")
        if not marks["d1"].isin([0, 1]).all():
            raise ValueError(f"{path.name}: marker d1 must be 0 (end) or 1 (start)")
        if marks[[f"d{j}" for j in range(2, 8)]].to_numpy().any():
            raise ValueError(f"{path.name}: marker bytes d2..d7 must be zero")

    iv, start = [], None
    for tm, flag in zip((marks["t_us"] - t0).to_numpy(), marks["d1"].to_numpy()):
        if flag == 1:
            if start is not None:
                raise ValueError(f"{path.name}: two start markers in a row")
            start = tm
        elif flag == 0:
            if start is None:
                raise ValueError(f"{path.name}: end marker without start")
            if tm <= start:
                raise ValueError(f"{path.name}: attack end must follow its start")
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
    if not jp.is_file():
        raise FileNotFoundError(f"{path.name}: required sidecar file not found: {jp.name}")
    info = json.loads(jp.read_text(encoding="utf-8"))
    if not isinstance(info, dict):
        raise ValueError(f"{jp.name}: sidecar must contain a JSON object")
    if "dropped_frames" not in info:
        raise ValueError(f"{jp.name}: missing required dropped_frames value")
    dropped_value = info["dropped_frames"]
    if isinstance(dropped_value, bool) or not isinstance(dropped_value, int) or dropped_value < 0:
        raise ValueError(f"{jp.name}: dropped_frames must be a non-negative integer")
    dropped = dropped_value
    if dropped:
        raise ValueError(f"{path.name}: recording reports {dropped} dropped frames")
    info.update(name=path.stem, session=session, type=typ, intensity=inten)
    return fr[["can_id", "dlc"] + hcrl.B + ["t_us", "label"]], bursts, info


def qc(fr, bursts, info):
    if fr.empty:
        raise ValueError(f"{info.get('name', 'run')}: cannot QC an empty recording")
    t = fr["t_us"].to_numpy(); cid = fr["can_id"].to_numpy()
    gaps = np.diff(t)
    out = {"run": info["name"], "frames": len(fr), "duration_s": round(t[-1] / 1e6, 1),
           "dropped": info.get("dropped_frames", "n/a"),
           "max_gap_ms": round(gaps.max() / 1000, 1) if len(gaps) else 0.0,
           "bursts": len(bursts)}
    for c, nominal in NOMINAL_US.items():
        g = np.diff(t[cid == c])
        out[f"{c:x}_median_us"] = float(np.median(g)) if len(g) else np.nan
        out[f"{c:x}_deviation_pct"] = (
            float((np.median(g) - nominal) / nominal * 100) if len(g) else np.nan
        )
    bad = sum(int(((fr["dlc"] <= j) & (fr[f"d{j}"] != 0)).sum()) for j in range(8))
    out["nonzero_padding"] = bad
    return out


def baseline_from_runs(frames_list):
    if not frames_list:
        raise ValueError("At least one normal run is required for a baseline")
    cnt, dur = pd.Series(dtype=float), 0.0
    for fr in frames_list:
        if fr.empty or not fr["t_us"].is_monotonic_increasing:
            raise ValueError("Normal runs must be non-empty and timestamp-sorted")
        cnt = cnt.add(fr["can_id"].value_counts(), fill_value=0)
        dur += (fr["t_us"].iloc[-1] - fr["t_us"].iloc[0]) / 1e6
    if dur <= 0:
        raise ValueError("Normal runs have zero total duration")
    rate = cnt / dur
    rate.index = rate.index.astype(np.int64); rate.name = "rate_hz"
    return rate


def build_dataset(W_ms, base, gap_us=500_000):
    parts, off, seg_offset = [], 0, 0
    files = sorted(BENCH.glob("S*.csv"))
    if not files:
        raise FileNotFoundError(f"No bench CSV recordings found in {BENCH}")
    for p in files:
        fr, bursts, info = load_run(p)
        w = hcrl.build_windows(fr, W_ms, base, gap_us)
        if len(bursts):
            w = hcrl.add_burst_id(w, bursts, W_ms)
            w["burst_id"] = np.where(w["burst_id"] >= 0, w["burst_id"] + off, -1)
        else:
            w["burst_id"] = -1
        off += len(bursts)
        w["seg"] = w["seg"] + seg_offset
        seg_offset = int(w["seg"].max()) + 1
        w["session"] = info["session"]; w["split"] = SESSION_SPLIT[info["session"]]
        w["source"] = info["type"] if info["type"] == "normal" else f'{info["type"]}_{info["intensity"]}'
        w["run"] = p.stem
        parts.append(w)
    return pd.concat(parts, ignore_index=True)