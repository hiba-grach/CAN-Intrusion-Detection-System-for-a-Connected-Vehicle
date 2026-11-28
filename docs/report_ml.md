# Machine-learning analysis report

## Scope

The notebooks parse HCRL traffic, construct time-window features, and train an
experimental decision tree. This is a research pipeline, not a deployed IDS or
a safety certification. HCRL data and bench data are different distributions;
the HCRL model must not be assumed to transfer to the bench.

## Reproducibility

1. Install `requirements.txt`.
2. Run notebooks 01 through 09 in order.
3. Run `python -m unittest discover -s ml\tests -v`.
4. Run notebook 10 for the synthetic bench pipeline, or provide the real
   recordings described in `bench_recording_protocol.md`.
5. Run notebook 11 only after firmware-exported `board_*.csv` files are placed
   beside the Python expected vectors.

Generated inventory and model metrics are stored under `ml/results/`. Rerun
notebook 09 after changes to the loader, window construction, evaluation, or
model configuration before quoting its saved metric CSVs.

## Evaluation definitions

- Window metrics use `label_any` and report false-positive rate on label-0
  windows, recall, and precision.
- Event metrics use the segment-aware 2-of-3 smoother. Skipped window IDs count
  as negative decisions, and smoothing resets at each segment boundary.
- `false_alarm_windows_per_emitted_quiet_hour` counts alarmed quiet windows.
  Its denominator is emitted quiet-window duration, not wall-clock time; the
  rate can overstate independent alarm events when alarms persist across
  adjacent windows. `false_alarm_events_per_emitted_quiet_hour` counts alarm
  starts separately. The older `false_alarms_per_hour` key remains as a
  compatibility alias for the window rate; new code should use the descriptive
  key.
- Detection delay is measured from the first window containing an injected
  frame and can therefore be overestimated by up to one window.

## Limitations and pending evidence

- Feature AUCs are exploratory within-recording comparisons and are not an
  independent test.
- The test split is temporal/burst-based to reduce leakage from neighboring
  windows, but the available HCRL recordings still limit generalization.
- Synthetic bench recordings test parser and pipeline behavior only. They are
  not real hardware evidence.
- Firmware parity remains unverified until board-generated feature CSVs are
  compared against the Python expected vectors.
- Dataset citation/licence details must be verified from the official source
  before publication.