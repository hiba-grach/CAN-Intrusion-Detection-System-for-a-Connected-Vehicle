"""Strict loaders for the HCRL attack CSVs and normal-traffic text file."""
from collections import Counter
from pathlib import Path
import re

import numpy as np
import pandas as pd


BYTE_COLS = [f"d{i}" for i in range(8)]
ATTACK_COLS = ["timestamp", "can_id", "dlc"] + BYTE_COLS + ["flag"]
NORMAL_PATTERN = re.compile(
    r"Timestamp:\s+(?P<timestamp>\d+(?:\.\d+)?)\s+"
    r"ID:\s+(?P<can_id>[0-9a-fA-F]+)\s+(?P<extra>\w+)\s+"
    r"DLC:\s+(?P<dlc>[0-8])(?:\s+(?P<data>.*))?"
)
TERMINAL_TIMESTAMP_PATTERN = re.compile(r"Timestamp:\s+\d+(?:\.\d+)?")


def _hex_series_to_int(series, field, maximum):
    mapping = {}
    for token in series.dropna().unique():
        try:
            value = int(str(token), 16)
        except ValueError as exc:
            raise ValueError(f"{field} contains invalid hexadecimal value {token!r}") from exc
        if not 0 <= value <= maximum:
            raise ValueError(f"{field} value {token!r} is outside 0..{maximum:#x}")
        mapping[token] = value
    return series.map(mapping)


def extract_attack_flags(chunk, dlc):
    """Select each row's flag from the column immediately after its DLC bytes."""
    raw_fields = chunk[BYTE_COLS + ["flag"]].to_numpy(dtype=object)
    flag_positions = np.minimum(dlc.to_numpy(dtype=np.int64), 8)
    flags = pd.Series(raw_fields[np.arange(len(chunk)), flag_positions], index=chunk.index)
    invalid_flags = ~flags.isin(["R", "T"])
    if invalid_flags.any():
        examples = flags[invalid_flags].head().tolist()
        raise ValueError(f"Unexpected flag values: {examples}")
    return flags


def clean_attack_chunk(chunk):
    """Convert one headerless HCRL attack CSV chunk to the standard schema."""
    missing = [column for column in ATTACK_COLS if column not in chunk.columns]
    if missing:
        raise ValueError(f"Attack chunk is missing columns: {missing}")

    dlc_numeric = pd.to_numeric(chunk["dlc"], errors="raise")
    if ((dlc_numeric < 0) | (dlc_numeric > 8) | (dlc_numeric % 1 != 0)).any():
        raise ValueError("DLC values must be integers in the range 0..8")
    dlc = dlc_numeric.astype(np.int8)

    flags = extract_attack_flags(chunk, dlc)

    timestamps = pd.to_numeric(chunk["timestamp"], errors="raise")
    if not np.isfinite(timestamps.to_numpy(dtype=np.float64)).all():
        raise ValueError("Timestamps must be finite numbers")

    out = pd.DataFrame(index=chunk.index)
    out["timestamp"] = timestamps.astype(np.float64)
    out["can_id"] = _hex_series_to_int(chunk["can_id"], "CAN ID", 0x7FF).astype(np.int16)
    out["dlc"] = dlc

    for index, column in enumerate(BYTE_COLS):
        values = chunk[column].where(dlc > index)
        out[column] = _hex_series_to_int(values, column, 0xFF)

    byte_count = out[BYTE_COLS].notna().sum(axis=1)
    if not byte_count.eq(dlc).all():
        raise ValueError("Some rows have a data-byte count different from DLC")

    out[BYTE_COLS] = out[BYTE_COLS].fillna(0).astype(np.uint8)
    out["label"] = flags.eq("T").astype(np.int8)
    return out[["timestamp", "can_id", "dlc"] + BYTE_COLS + ["label"]]


def load_attack_file(path, chunksize=500_000):
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Attack dataset file not found: {path}")
    if chunksize <= 0:
        raise ValueError("chunksize must be a positive integer")

    chunks = pd.read_csv(
        path,
        header=None,
        names=ATTACK_COLS,
        dtype=str,
        chunksize=chunksize,
    )
    parts = [clean_attack_chunk(chunk) for chunk in chunks]
    if not parts:
        raise ValueError(f"Attack dataset is empty: {path}")

    result = pd.concat(parts, ignore_index=True)
    if not result["timestamp"].is_monotonic_increasing:
        raise ValueError(f"{path.name}: timestamps are not sorted")
    return result


def load_normal_file(path, allow_terminal_timestamp=True):
    """Load normal traffic; tolerate only the dataset's timestamp-only final line."""
    path = Path(path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Normal dataset file not found: {path}")

    timestamps, can_ids, dlcs, payloads = [], [], [], []
    extras = Counter()
    blank_lines = 0
    terminal_timestamp_lines = 0
    unmatched = []
    bad_payloads = []
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    nonblank_line_numbers = [i for i, line in enumerate(lines) if line.strip()]
    final_nonblank = nonblank_line_numbers[-1] if nonblank_line_numbers else -1

    for line_number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line:
            blank_lines += 1
            continue

        match = NORMAL_PATTERN.fullmatch(line)
        if match is None:
            if (
                allow_terminal_timestamp
                and line_number - 1 == final_nonblank
                and TERMINAL_TIMESTAMP_PATTERN.fullmatch(line)
            ):
                terminal_timestamp_lines += 1
                continue
            unmatched.append((line_number, line))
            continue

        fields = match.groupdict()
        dlc = int(fields["dlc"])
        data = (fields["data"] or "").split()
        if len(data) != dlc:
            bad_payloads.append((line_number, line))
            continue

        try:
            can_id = int(fields["can_id"], 16)
            payload = [int(value, 16) for value in data]
        except ValueError as exc:
            raise ValueError(f"{path.name}:{line_number}: invalid hexadecimal field") from exc
        if can_id > 0x7FF or any(value > 0xFF for value in payload):
            raise ValueError(f"{path.name}:{line_number}: CAN ID or data byte is out of range")

        timestamps.append(float(fields["timestamp"]))
        can_ids.append(can_id)
        dlcs.append(dlc)
        payloads.append(payload + [0] * (8 - dlc))
        extras[fields["extra"]] += 1

    if unmatched or bad_payloads:
        raise ValueError(
            f"{path.name}: rejected malformed rows; "
            f"unmatched={unmatched[:3]}, invalid_DLC_payload={bad_payloads[:3]}"
        )
    if not timestamps:
        raise ValueError(f"{path.name}: no CAN frames were parsed")

    timestamp_array = np.asarray(timestamps, dtype=np.float64)
    if not np.isfinite(timestamp_array).all():
        raise ValueError(f"{path.name}: timestamps must be finite")
    if np.any(np.diff(timestamp_array) < 0):
        raise ValueError(f"{path.name}: timestamps are not sorted")

    data_array = np.asarray(payloads, dtype=np.uint8)
    result = pd.DataFrame({
        "timestamp": timestamp_array,
        "can_id": np.asarray(can_ids, dtype=np.int16),
        "dlc": np.asarray(dlcs, dtype=np.int8),
        **{f"byte_{i}": data_array[:, i] for i in range(8)},
        "label": np.zeros(len(timestamps), dtype=np.int8),
    })
    result.attrs["loader_report"] = {
        "physical_lines": len(lines),
        "blank_lines": blank_lines,
        "accepted_terminal_timestamp_lines": terminal_timestamp_lines,
        "parsed_frames": len(result),
        "extra_field_values": dict(extras),
    }
    return result
