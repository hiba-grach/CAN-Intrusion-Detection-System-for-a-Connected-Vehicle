# Feature specification (Python reference -> embedded implementation)

## Time and window contract

All timestamps are integer microseconds in `hcrl.py`; input captures are sorted
before processing. A segment begins at the first frame or after a gap strictly
greater than `gap_us`. Window index `w` restarts at zero in each segment. For
window duration `W_ms`, window `w` covers
`[segment_start + w * W, segment_start + (w + 1) * W)`, where `W = W_ms * 1000`.

The HCRL analysis defaults to `W_ms=100` and `gap_us=100_000`. The notebooks also
produce 50 ms HCRL vectors. Bench windows use 100 or 200 ms and default to
`gap_us=500_000`. These are separate configurations; a model and its reference
vectors must record the exact window and gap values it uses.

Only complete, non-empty windows are emitted. Empty windows and the final
incomplete window in each segment are omitted. Since omitted windows leave gaps
in `w`, smoothing must use the actual window indices; a missing index is a
negative decision. The first frame in a window may use the previous frame's
gap, provided both frames are in the same segment.

Ground-truth labels are for offline evaluation only and are not available to the
on-device feature extractor.

## Feature definitions

| # | Feature | Definition | Type | Notes |
|---|---|---|---|---|
| 1 | `n_frames` | Number of frames in the window | integer | |
| 2 | `n_unique_ids` | Number of distinct standard CAN IDs | integer | 11-bit ID range |
| 3 | `unknown_share` | Frames whose ID is absent from the normal whitelist divided by `n_frames` | float | Whitelist comes from the normal training portion |
| 4 | `max_id_share` | Largest per-ID frame count divided by `n_frames` | float | |
| 5 | `id_entropy` | `-sum(p_i * log2(p_i))`, where `p_i=count_i/n_frames` | float | |
| 6 | `gap_min_us` | Minimum time since the immediately preceding frame in the same segment | integer-valued float | If no gap is available in a window, use `W` microseconds |
| 7 | `gap_std_us` | Population standard deviation of those same gaps | float | Use zero when no gap is available |
| 8 | `same_payload_share` | Share of frames whose zero-padded 8-byte payload equals the previous payload for the same ID | float | First frame per ID and segment is false |
| 9 | `rate_dev_rel` | `sum_i(abs(count_i - E_i)) / sum_i(E_i)`, where `E_i=rate_i*W_seconds` | float | Missing whitelisted IDs contribute their expected rate; unknown IDs have `E_i=0` |

Baseline rates are learned from normal traffic only and saved as
`ml/results/baseline_rate_hz.csv`. The test-vector pairs under
`ml/results/test_vectors/` use `frames_*.csv` as input and
`expected_*_w*.csv` as Python output.

`compare_features` uses `rtol=1e-4` and `atol=1e-6` by default, and reports
missing/extra windows separately. The parity notebook also requires
board-generated `board_*.csv` files; Python vectors alone do not prove embedded
parity.