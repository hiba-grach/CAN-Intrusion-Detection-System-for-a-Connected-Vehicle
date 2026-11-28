import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.tree import DecisionTreeClassifier

from hcrl import FEATURES
from export_tree import tree_to_c_header, predict_manual
from paths import MODELS_DIR, PROCESSED_DIR


def retrain_hcrl():
    frames = pd.concat(
        [
            pd.read_parquet(PROCESSED_DIR / "windows_normal_w100.parquet"),
            *(pd.read_parquet(PROCESSED_DIR / f"windows_{name}_w100.parquet")
              for name in ("dos", "fuzzy", "gear", "rpm")),
        ],
        ignore_index=True,
    )
    train = frames[frames["split"] == "train"]
    clf = DecisionTreeClassifier(
        max_depth=3,
        min_samples_leaf=50,
        random_state=0,
    ).fit(train[FEATURES], train["label_any"])

    assert np.array_equal(
        predict_manual(clf, frames[FEATURES].to_numpy()),
        clf.predict(frames[FEATURES]),
    )
    joblib.dump(clf, MODELS_DIR / "ids_tree.joblib")
    (MODELS_DIR / "ids_tree.h").write_text(
        tree_to_c_header(clf, FEATURES, 100),
        encoding="utf-8",
    )
    meta = {
        "features": FEATURES,
        "window_ms": 100,
        "gap_us": 100_000,
        "max_depth": 3,
        "min_samples_leaf": 50,
        "random_state": 0,
        "nodes": int(clf.tree_.node_count),
        "sklearn": sklearn.__version__,
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "classes": [int(c) for c in clf.classes_],
        "split": "bursts 0-59% train, 60-79% val, 80-100% test; normal file by time 60/20/20",
    }
    (MODELS_DIR / "ids_tree_meta.json").write_text(
        json.dumps(meta, indent=2),
        encoding="utf-8",
    )


def retrain_bench():
    frames = pd.read_parquet(PROCESSED_DIR / "bench_windows_w100.parquet")
    train_val = frames[frames["split"].isin(["train", "val"])]
    clf = DecisionTreeClassifier(
        max_depth=3,
        min_samples_leaf=20,
        random_state=0,
    ).fit(train_val[FEATURES], train_val["label_any"])

    assert np.array_equal(
        predict_manual(clf, frames[FEATURES].to_numpy()),
        clf.predict(frames[FEATURES]),
    )
    joblib.dump(clf, MODELS_DIR / "ids_tree_bench.joblib")
    (MODELS_DIR / "ids_tree_bench.h").write_text(
        tree_to_c_header(clf, FEATURES, 100),
        encoding="utf-8",
    )
    meta = {
        "features": FEATURES,
        "window_ms": 100,
        "gap_us": 500_000,
        "max_depth": 3,
        "min_samples_leaf": 20,
        "random_state": 0,
        "nodes": int(clf.tree_.node_count),
        "trained_on": "bench sessions S1+S2",
        "tested_on": "bench session S3",
    }
    (MODELS_DIR / "ids_tree_bench_meta.json").write_text(
        json.dumps(meta, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    retrain_hcrl()
    retrain_bench()
