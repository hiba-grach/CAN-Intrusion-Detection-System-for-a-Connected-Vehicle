# Vehicle CAN Intrusion-Detection Research Pipeline

This repository contains a Python research pipeline for inspecting Controller
Area Network (CAN) traffic, studying normal and attack captures, calculating
window-level features, and training an experimental decision-tree classifier.
It also prepares reference outputs for a possible embedded implementation.

**This is a research prototype—not a deployed or safety-validated
intrusion-detection system.** Firmware parity and real-device validation are
pending.

## What the project does

- Parses normal and attack traffic from the HCRL Car-Hacking Dataset.
- Analyzes CAN-ID timing, attack bursts, and recording gaps.
- Builds nine features over fixed-duration traffic windows.
- Trains and evaluates a small decision tree.
- Exports reference vectors and a C header for embedded comparison.
- Supports a separate bench-data pipeline, including synthetic data for
  testing the pipeline itself.

## Data

The raw dataset is **not included** in this repository. Obtain it from its
official source and follow its citation and licensing terms.

The attack captures are:

- `DoS_dataset.csv`
- `Fuzzy_dataset.csv`
- `gear_dataset.csv`
- `RPM_dataset.csv`

The normal capture is `normal_run_data.txt`.

The path resolver checks for the attack files in
`Dataset/9) Car-Hacking Dataset/` first, then in `ml/data/raw/`. For normal
traffic, it prefers `ml/data/raw/normal_run_data.txt`. See `ml/src/paths.py`
for the exact path rules.

Attack CSVs are headerless. Their fields contain a timestamp, CAN ID, DLC,
payload bytes, and an `R` or `T` flag. Since short rows contain fewer payload
bytes, the flag position depends on the DLC. The parser uses that position,
validates the row, converts hexadecimal values, and pads unused payload bytes
with zero.

The normal capture uses a different text format. Its parser accepts one
timestamp-only trailer only when it is the final nonblank line; other malformed
rows are rejected.

## Setup

Use Python 3.11 or newer. From the repository root:

```bash
python -m pip install -r requirements.txt
```

## Notebook workflow

Open the notebooks under `ml/notebooks/` in VS Code or Jupyter and run them in
order:

1. `01_raw_inspection.ipynb` — inspect input files and their formats.
2. `02_load_attack_files.ipynb` — parse attack captures and save processed
   Parquet files.
3. `03_inventory.ipynb` — parse normal traffic and summarize the datasets.
4. `04_normal_traffic.ipynb` — analyze normal traffic timing and payloads.
5. `05_attacks.ipynb` — explore attack IDs, bursts, and injected traffic.
6. `06_windows_and_bench.ipynb` — examine window labels and compare traffic
   scales.
7. `07_data_quality.ipynb` — investigate timestamp gaps and recording
   segments.
8. `08_window_features.ipynb` — build and inspect window features and reference
   vectors.
9. `09_train_tree.ipynb` — select, train, and evaluate the experimental tree.
10. `10_bench_pipeline.ipynb` — run the bench-data pipeline. Synthetic
    recordings test pipeline behavior only; they are not real-hardware
    evidence.
11. `11_verification.ipynb` — compare Python reference vectors with
    board-generated vectors. This step requires `board_*.csv` files from the
    embedded implementation; those files are not included.

The project's shared loaders, paths, feature construction, evaluation, and
bench logic are in `ml/src/`.


## Run order

Run order: 01, 02, 03, 04, 05, 06, 07, 08, then the last cell of 07, then 09, 10, 11.
Notebook 10 uses synthetic data while USE_SYNTH = True; set it to False once real bench
recordings are in ml/data/bench. Only the model file without "_synth" goes to the firmware.


## Features and windows

The reference pipeline calculates nine features per window:

`n_frames`, `n_unique_ids`, `unknown_share`, `max_id_share`, `id_entropy`,
`gap_min_us`, `gap_std_us`, `same_payload_share`, and `rate_dev_rel`.

HCRL reference vectors use 50 ms and 100 ms windows. Bench windows use 100 ms
and 200 ms. Window and gap settings are recorded in the project contracts;
change the Python reference, generated vectors, model metadata, and embedded
implementation together if those settings change.


## Models

`ml/models/ids_tree.h` is the HCRL development model, trained by notebook 09. It is not meant
for the bench. `ml/models/ids_tree_bench.h` (no `_synth` in the name) is the deployed model,
trained by notebook 10 on real bench recordings. Files ending in `_synth` come from synthetic
data and only test code paths. Notebooks are the single source of truth for both models.
Run notebook 07's last cell after notebook 08, because it reads the window files.

## Tests

Run the Python unit tests from the repository root:

```bash
python -m unittest discover -s ml/tests -v
```

These tests verify Python behavior. They do **not** establish firmware parity
or real-device detection performance.

## Important limitations

- HCRL burst boundaries are inferred from injected-frame timing; they are not
  ground-truth event boundaries.
- Long timestamp gaps may indicate recording discontinuities. Whole-file
  frames-per-second values should not be interpreted as active bus load without
  accounting for those gaps.
- Feature AUCs are exploratory within-recording comparisons, not held-out
  detector performance.
- HCRL and bench traffic differ; an HCRL-trained model should not be assumed to
  transfer to the bench.
- Synthetic bench results test code paths only. They are not real-hardware
  validation.
- Firmware parity remains unverified until board-generated vectors are
  compared with the Python reference.

## Attribution and licensing

The dataset is not redistributed here. Verify its official citation and
licensing terms before using or publishing results. Dataset terms are separate
from the license for this repository's code. Add a repository `LICENSE` file
if you intend to grant others permission to reuse the code.
