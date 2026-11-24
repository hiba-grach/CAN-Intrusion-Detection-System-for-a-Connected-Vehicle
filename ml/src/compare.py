import numpy as np, pandas as pd

def compare_features(expected_csv, board_csv, cols, rtol=1e-4, atol=1e-6):
    e = pd.read_csv(expected_csv).set_index("w")
    b = pd.read_csv(board_csv).set_index("w")
    common = e.index.intersection(b.index)
    print(f"windows: expected {len(e)}, board {len(b)}, in common {len(common)}")
    only_e, only_b = e.index.difference(b.index), b.index.difference(e.index)
    if len(only_e) or len(only_b):
        print("  only in expected:", list(only_e[:10]), "| only on board:", list(only_b[:10]))
    rows = []
    for c in cols:
        x, y = e.loc[common, c].to_numpy(float), b.loc[common, c].to_numpy(float)
        bad = ~np.isclose(x, y, rtol=rtol, atol=atol)
        rows.append({"feature": c, "mismatches": int(bad.sum()),
                     "max_abs_diff": float(np.abs(x - y).max()) if len(x) else np.nan,
                     "first_bad_w": int(common[bad][0]) if bad.any() else None})
    return pd.DataFrame(rows).set_index("feature")