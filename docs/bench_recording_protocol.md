# Bench recording protocol (B -> A)

## Logger
- A separate ESP32 + SN65HVD230, TWAI in LISTEN-ONLY, 500 kbit/s. It never transmits.
- Timestamp every frame with esp_timer_get_time() (integer microseconds, one clock for all frames).
- Must not drop frames at the worst-case DoS rate (about 4,000 frames/s). Log to microSD with a
  RAM buffer, or stream binary over USB and convert on the PC. Count dropped frames and write the
  count into the sidecar JSON. A run with drops > 0 is discarded.
- The IDS response (relay, safe mode) is DISABLED during all recordings.

## File format (one CSV per run, header row, decimal numbers)
t_us,can_id,dlc,d0,d1,d2,d3,d4,d5,d6,d7
- Bytes beyond the DLC are written as 0. Never edit a recorded file by hand.
- A sidecar JSON with the same basename is required, for example `S1_dos_max_01.json`.
  It must contain an integer `dropped_frames` count; a run with any dropped frames is rejected.
  Recommended additional fields are `firmware_commit` and `notes`.

## Labels: marker frames sent by the ATTACKER tool
- ID `0x7F0` is reserved for markers and must not be used by ordinary or fuzzy traffic.
- Marker frame: ID `0x7F0`, DLC 8; `d0` is attack code (1 dos, 2 fuzzy, 3 spoof), `d1` is 1 at attack START and 0 at attack END, and `d2..d7` are zero.
- Fuzzy traffic generators must exclude `0x7F0`. If one selects it, remap that frame to `0x7EF`; otherwise the loader will interpret it as a marker.
- The logger records markers like any frame. The analysis loader validates and removes them before computing features.
- Fallback if the attacker can't send them: a button on the logger inserts the same marker frame
  into its own log when the operator starts and stops the attack (label noise of a few 100 ms).

## File names
{session}_{type}_{intensity}_{nn}.csv, for example S1_normal_none_01.csv, S2_dos_max_01.csv

## Sessions (separate power-ups; S3 recorded last; nothing is tuned between S2 and S3)
- Same firmware commit in all sessions; write it in the JSON.
- `bench.py` maps S1/S2/S3 to train/validation/test respectively. Keep the sessions separate.

## Runs
Normal run: 5 min of scripted behaviour (idle, accelerate and decelerate, brake presses,
Wi-Fi/MQTT commands). Attack run: 12 cycles of 8 s quiet + 5 s attack (about 2.6 min).

| Type | Intensity | Meaning |
|---|---|---|
| dos | max | ID 0x000, 8 zero bytes, back-to-back as fast as the bus allows |
| dos | mid | ID 0x000, 1 frame/ms |
| fuzzy | high | random ID 0-0x7FF, random data, 1000 frames/s |
| fuzzy | low | same, 200 frames/s |
| spoof | high | ID 0x100 with a fixed fake RPM, 250 frames/s |
| spoof | low | ID 0x100 with a fixed fake RPM, 50 frames/s (doubles the legitimate rate) |
| spoof | stealth | S3 only: ID 0x100, 50 frames/s, plausible RPM, incrementing counter byte |

| Session | Normal runs | Attack runs (per type/intensity combo, 6 combos) |
|---|---|---|
| S1 (train) | 6 (30 min) | 3 |
| S2 (validation) | 2 (10 min) | 1 |
| S3 (test) | 6 (30 min; 12 = 60 min is better) | 3, plus 1 stealth run |

The loader reports timing deviation from the nominal periods for IDs `0x100`
(20 ms) and `0x200` (50 ms). This is a quality-control indicator, not an
automatic pass/fail threshold. Agree any threshold with the recording team
before collecting the final test session.

## After every run
Check: dropped_frames = 0, 12 start/end marker pairs, no timestamp jump. Don't overwrite files.