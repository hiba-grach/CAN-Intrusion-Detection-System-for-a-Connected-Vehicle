# HCRL Car-Hacking dataset summary

## Source and attribution

The files are from the Hacking and Countermeasure Research Lab (HCRL)
Car-Hacking dataset. Record the exact download URL, version/date, required
citation, and licence/terms from the official distribution before publishing
results. These details have not been independently verified in this workspace;
do not infer a licence or cite an unverified paper.

## Parsed inventory

`ml/results/inventory_summary.csv` is the generated frame-level inventory. The
current checked output contains:

| Capture | Frames | Injected (`T`) | Duration (s) | Distinct IDs |
|---|---:|---:|---:|---:|
| normal | 988,871 | 0 | 506.4 | 27 |
| dos | 3,665,771 | 587,521 | 2,832.7 | 27 |
| fuzzy | 3,838,860 | 491,847 | 5,487.2 | 2,048 |
| gear | 4,443,142 | 597,252 | 8,019.0 | 26 |
| rpm | 4,621,702 | 654,897 | 10,179.0 | 26 |

These are parser outputs, not a guarantee that every release of the source
dataset has the same counts. Compare them with the official dataset description
after recording its version and download source. Whole-file frames/second
includes long capture gaps and should not be interpreted as active bus load.

## Active-time inventory (segments split at gaps > 100 ms)

| Capture | Segments | Total span (s) | Active time (s) | Active frames/s | Largest timestamp jump (s) |
|---|---:|---:|---:|---:|---:|
| normal | 1 | 506.4 | 506.4 | 1952.6 | 0.006 |
| dos | 6 | 2832.7 | 2809.6 | 1304.7 | 22.358 |
| fuzzy | 6 | 5487.2 | 2945.9 | 1303.1 | 2539.482 |
| gear | 6 | 8019.0 | 2430.1 | 1828.4 | 5588.126 |
| rpm | 9 | 10179.0 | 2432.5 | 1900.0 | 7744.935 |

Each attack file contains one large timestamp jump plus a few short silences of 0.1 to 0.7 s.
The cause is not established from the data. Whole-file frames per second therefore understates
the real bus rate and must not be used for bus load. Source: `ml/results/active_rates.csv`.

## Normal capture parsing

The checked normal capture has 988,872 physical lines: 988,871 parsed CAN frames
and one final timestamp-only line. The strict loader accepts that trailer only
when it is the final nonblank line. It rejects malformed nonterminal lines,
invalid DLC/payload lengths, out-of-range IDs/bytes, and unsorted timestamps.
Notebook 03 prints the full loader report so the count can be rechecked whenever
the raw file changes.

## Attack capture parsing

Attack captures are headerless CSVs with `timestamp`, `can_id`, `dlc`, up to
eight data bytes, and an `R`/`T` flag. For DLC below eight the flag occupies the
column immediately after the final data byte; for DLC 8 it is in the final
column. The loader selects that position using DLC instead of horizontal
forward-fill. It validates each frame before saving the standardized Parquet
schema.

## Analysis limitations

- Burst boundaries are inferred from injected-frame gaps, not supplied event
  ground truth.
- HCRL feature AUCs are within-recording exploratory comparisons. They are not
  held-out detector performance.
- The normal recording contains a long timestamp span relative to its frame
  count; use active segments when interpreting rates.
- HCRL does not establish performance on the separate bench CAN network.
- The exact official citation and dataset licence remain an explicit
  publication prerequisite.