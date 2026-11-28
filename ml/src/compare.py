import numpy as np, pandas as pd

def compare_features(expected_csv, board_csv, cols, rtol=1e-4, atol=1e-6):
    e = pd.read_csv(expected_csv)
    b = pd.read_csv(board_csv)
    if "w" not in e or "w" not in b:
        raise ValueError("Both files must include the window index column 'w'")
    expected_has_seg, board_has_seg = "seg" in e, "seg" in b
    if expected_has_seg != board_has_seg:
        raise ValueError("Both files must either include the segment column 'seg' or omit it")
    keys = ["seg", "w"] if expected_has_seg else ["w"]
    if e.duplicated(keys).any() or b.duplicated(keys).any():
        raise ValueError(f"Window keys {keys} must uniquely identify each row")
    missing_columns = [column for column in cols if column not in e or column not in b]
    if missing_columns:
        raise ValueError(f"Feature columns missing from one or both files: {missing_columns}")
    e = e.set_index(keys)
    b = b.set_index(keys)
    common = e.index.intersection(b.index)
    print(f"windows: expected {len(e)}, board {len(b)}, in common {len(common)}")
    only_e, only_b = e.index.difference(b.index), b.index.difference(e.index)
    if len(only_e) or len(only_b):
        print("  only in expected:", list(only_e[:10]), "| only on board:", list(only_b[:10]))
    rows = []
    for c in cols:
        x, y = e.loc[common, c].to_numpy(float), b.loc[common, c].to_numpy(float)
        bad = ~np.isclose(x, y, rtol=rtol, atol=atol)
        first_bad = common[bad][0] if bad.any() else None
        if first_bad is not None and len(keys) > 1:
            first_bad = tuple(first_bad)
        rows.append({"feature": c, "mismatches": int(bad.sum()),
                     "max_abs_diff": float(np.abs(x - y).max()) if len(x) else np.nan,
                     "first_bad_w": first_bad,
                     "missing_windows": len(only_e), "extra_windows": len(only_b),
                     "alignment_ok": not (len(only_e) or len(only_b))})
    return pd.DataFrame(rows).set_index("feature")