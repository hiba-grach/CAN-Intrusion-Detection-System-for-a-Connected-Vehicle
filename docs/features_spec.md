# Feature specification (Person B -> Person C)

Window: W = __ ms, tumbling. Window k covers t in [k*W, (k+1)*W) counted from the first frame
after boot or after a silence longer than GAP = __ ms. A window is emitted when a frame of a
later window arrives. The last incomplete window is never emitted. Empty windows are not emitted.
Time is integer microseconds. The label/ground truth is NOT available on the car.

| # | Feature | Definition | Type | Notes |
|---|---|---|---|---|
| 1 | n_frames | frames in the window | int | |
| 2 | n_unique_ids | distinct CAN IDs in the window | int | bitmap of 2048 bits, cleared each window |
| 3 | unknown_share | frames whose ID is not in the whitelist / n_frames | float | whitelist = baseline_rate_hz.csv |
| 4 | max_id_share | (frames of the most frequent ID) / n_frames | float | per-ID counters |
| 5 | id_entropy | -sum(p*log2 p) over IDs, p = count_id / n_frames | float | |
| 6 | gap_min_us | min over frames of (t_frame - t_previous_frame) | int | previous frame may belong to the previous window; none for the very first frame |
| 7 | gap_std_us | population std of the same gaps | float | use int64 sums of g and g*g, not float32 |
| 8 | same_payload_share | share of frames whose 8-byte payload (zero-padded) equals the last payload of the same ID | float | first frame of an ID counts as "not same" |
| 9 | rate_dev_rel | sum_id |count_id - E_id| / sum_id E_id, E_id = rate_id * W | float | IDs outside the whitelist have E = 0; absent IDs add E_id |

Baseline: ml/results/baseline_rate_hz.csv (ID -> expected frames/s).
Test: ml/results/test_vectors/ (frames_*.csv -> expected_*.csv). Float tolerance 1e-4 relative.
Open questions: W (50 or 100 ms, bench may need more), GAP, final feature subset.