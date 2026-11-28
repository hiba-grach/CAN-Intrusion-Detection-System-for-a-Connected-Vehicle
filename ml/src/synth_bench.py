"""Synthetic bench recordings, ONLY to test the pipeline. Never report results from them."""
import json
import numpy as np, pandas as pd
from pathlib import Path

def _periodic(rng, dur_us, cid, period):
    n = dur_us // period; i = np.arange(n)
    t = i * period + rng.normal(0, 30, n).astype(np.int64)
    d = np.zeros((n, 8), np.int64)
    if cid == 0x100:
        rpm = 2000 + (300 * np.sin(i / 50)).astype(int)
        d[:, 0], d[:, 1], d[:, 2] = rpm >> 8, rpm & 255, 40 + i % 30
    else:
        d[:, 0] = (i // 200) % 2
    d[:, 7] = i % 256
    return t, np.full(n, cid), d

def make_run(path, typ, inten, cycles=12, quiet=8, atk=5, normal_s=300, seed=0):
    rng = np.random.default_rng(seed)
    dur = int((cycles * (quiet + atk) if typ != "normal" else normal_s) * 1e6)
    T, I, D = [], [], []
    for cid, per in ((0x100, 20_000), (0x200, 50_000)):
        t, c, d = _periodic(rng, dur, cid, per); T.append(t); I.append(c); D.append(d)
    if typ != "normal":
        code = {"dos": 1, "fuzzy": 2, "spoof": 3}[typ]
        period = {"dos": {"max": 300, "mid": 1000}, "fuzzy": {"high": 1000, "low": 5000},
                  "spoof": {"high": 4000, "low": 20_000}}[typ][inten]
        for k in range(cycles):
            s = int((quiet + k * (quiet + atk)) * 1e6); e = s + int(atk * 1e6)
            tt = np.arange(s, e, period); n = len(tt)
            d = np.zeros((n, 8), np.int64)
            if typ == "dos":
                cid = np.zeros(n, np.int64)
            elif typ == "fuzzy":
                cid = rng.integers(0, 0x800, n)
                cid[cid == 0x7F0] = 0x7EF          # keep in-range, avoid marker ID
                d = rng.integers(0, 256, (n, 8))
            else:
                cid = np.full(n, 0x100); d[:, 0], d[:, 1] = 35, 40
            T.append(tt); I.append(cid); D.append(d)
            for tm, flag in ((s, 1), (e, 0)):
                m = np.zeros((1, 8), np.int64); m[0, 0], m[0, 1] = code, flag
                T.append(np.array([tm])); I.append(np.array([0x7F0])); D.append(m)
    t = np.concatenate(T); order = np.argsort(t, kind="stable")
    df = pd.DataFrame(np.concatenate(D)[order], columns=[f"d{j}" for j in range(8)])
    df.insert(0, "dlc", 8); df.insert(0, "can_id", np.concatenate(I)[order])
    df.insert(0, "t_us", np.clip(t[order], 0, None) + 1_000_000)
    df.to_csv(path, index=False)
    Path(path).with_suffix(".json").write_text(json.dumps({"dropped_frames": 0, "synthetic": True}))

def make_all(folder):
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True); seed = 0
    for s, n_norm in (("S1", 3), ("S2", 1), ("S3", 2)):
        for k in range(n_norm):
            make_run(folder / f"{s}_normal_none_{k + 1:02d}.csv", "normal", "none", normal_s=120, seed=seed); seed += 1
        for typ, ints in (("dos", ("max", "mid")), ("fuzzy", ("high", "low")), ("spoof", ("high", "low"))):
            for it in ints:
                make_run(folder / f"{s}_{typ}_{it}_01.csv", typ, it, cycles=8, seed=seed); seed += 1