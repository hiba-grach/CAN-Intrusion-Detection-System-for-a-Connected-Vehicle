# Project data and model contracts

This document records the shared Python/embedded expectations. If a value
changes, update the feature implementation, vectors, model metadata, and the
embedded implementation together.

## Raw capture inputs

### HCRL attack CSVs

- Headerless; fields are timestamp, standard 11-bit CAN ID in hexadecimal,
  integer DLC in 0..8, exactly DLC hexadecimal data bytes, then flag `R` or `T`.
- Because the source omits unused byte columns, a row's flag shifts to column
  `3 + DLC`; DLC 8 places it in the final field.
- Timestamps must be finite and nondecreasing. CAN IDs must be in `0..0x7FF`,
  data bytes in `0..0xFF`, and the parsed payload length must equal DLC.
- Standardized Parquet columns are `timestamp`, `can_id`, `dlc`, `d0`..`d7`,
  `label`. Missing payload bytes are zero-padded. `label=1` means `T`.

### Normal text capture

- Each frame is `Timestamp: <seconds> ID: <hex-id> <extra> DLC: <0..8> <bytes>`.
- The source has no `R`/`T` label; standardized `label` is always zero.
- Exactly one final timestamp-only trailer may be accepted, and only when it is
  the last nonblank line. All other malformed lines are errors.
- Standardized payload columns are `byte_0`..`byte_7`, zero-padded beyond DLC.

## Window and feature interface

- Time unit inside the reference implementation: integer microseconds.
- Segment boundary: a timestamp gap strictly greater than `gap_us`.
- HCRL default: `W_ms=100`, `gap_us=100_000`; HCRL reference vectors also
  include 50 ms. Bench pipeline default gap is 500,000 us; benchmarked windows
  are 100 and 200 ms.
- Windows are tumbling, relative to the first frame of each segment. Empty and
  final incomplete windows are omitted. The `(seg, w)` pair uniquely identifies
  an emitted window.
- Feature order is `hcrl.FEATURES`: `n_frames`, `n_unique_ids`,
  `unknown_share`, `max_id_share`, `id_entropy`, `gap_min_us`, `gap_std_us`,
  `same_payload_share`, `rate_dev_rel`.
- If a window has no valid inter-frame gap, `gap_min_us=W_ms*1000` and
  `gap_std_us=0`; these sentinels are assigned by the shared window builder.
- Segment identifiers are unique across recordings when runs are combined;
  never use a fixed per-run offset that could overlap a long recording's
  segment IDs.
- `label_any` is an offline label: at least one injected frame in the window.
  Labels are not part of on-device feature generation.
- The baseline/whitelist is derived from normal training traffic only.

## Evaluation interface

- All predictions must be binary values 0 or 1.
- The default event alarm is a 2-of-3 decision over consecutive window indices;
  skipped windows are negative and smoothing resets across segments.
- Window false-positive rate is false positives divided by label-0 windows.
- False-alarm-window rate is alarmed quiet windows divided by emitted quiet
  window hours. This is explicitly not wall-clock quiet duration. Alarm starts
  are reported separately as false-alarm events.
- Feature comparison aligns by `w`, or by `(seg, w)` when segment IDs are
  provided. Defaults are `rtol=1e-4`, `atol=1e-6`; missing and extra windows are
  not silently aligned away.

## Bench recording interface

- One CSV per run: `t_us,can_id,dlc,d0,d1,d2,d3,d4,d5,d6,d7`.
- `t_us` is integer microseconds, monotonically increasing, and uses one clock
  for all frames. CAN IDs are standard 11-bit; DLC is 0..8; bytes after DLC are
  zero.
- Sidecar JSON is mandatory and must contain `dropped_frames: 0`; nonzero drops
  invalidate the run.
- Marker ID `0x7F0` is reserved and removed before feature generation. It must
  not occur as ordinary/fuzzy traffic. Marker DLC is 8, `d0` attack code,
  `d1` start/end bit, and `d2..d7` zero.
- Marker intervals must be complete, ordered start/end pairs, and the marker
  attack code must match the run type.
- Bench QC reports timing deviation against nominal 20 ms (`0x100`) and 50 ms
  (`0x200`) periods. This is diagnostic only; the acceptance threshold must be
  agreed before final test-session collection.
- Run/session assignment and the full recording procedure are specified in
  `bench_recording_protocol.md`.

## Evidence status

Passing Python tests validates the Python contract only. Real bench captures,
firmware-generated vectors, and parity comparison are separate evidence and
must not be claimed until those files are available and checked.

## Frozen decisions

| Item | Value |
|---|---|
| Label rule | `label_any`: a window is an attack if it contains at least one injected frame |
| HCRL window / gap | 100 ms / 100,000 us |
| Bench window / gap | chosen by the rule in notebook 10 (default 100 ms) / 500,000 us |
| Burst definition | injected frames less than 1.0 s apart |
| Baseline | first 60% of the normal HCRL file; first-session (S1) normal runs on the bench |
| Alarm | 2 of 3 consecutive windows predicted as attack |
| Deployed model | `ids_tree_bench.h` only (trained on real bench data). `ids_tree.h` is the HCRL development model |