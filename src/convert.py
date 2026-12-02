"""
Convert JSON gaze logs into recordings the benchmark can read.

A gaze log is what a web study (for example one running in RUXAILAB)
can save while it shows the targets:

    {"samples": [
        {"t": 0,  "target_id": 1, "target_x": 500, "target_y": 350,
         "x": 512.3, "y": 340.1},
        {"t": 33, "target_id": 1, "target_x": 500, "target_y": 350,
         "x": null, "y": null}
    ]}

t is the time in milliseconds (optional). x and y are null when the
tracker returned no gaze point. A plain list of samples also works.
"""

import json
from pathlib import Path

import pandas as pd


REQUIRED_FIELDS = ["target_id", "target_x", "target_y"]


def log_to_recording(log):
    """
    Turn a gaze log into a recording table (the CSV format of the loader).

    Args:
        log: a dict with a "samples" list, or the list of samples itself
    """

    samples = log.get("samples") if isinstance(log, dict) else log

    if not samples:
        raise ValueError("the gaze log has no samples")

    rows = []

    for index, sample in enumerate(samples):
        missing = [name for name in REQUIRED_FIELDS if sample.get(name) is None]

        if missing:
            raise ValueError(
                f"sample {index} is missing: " + ", ".join(missing)
            )

        rows.append(
            {
                "target_id": sample["target_id"],
                "target_x": sample["target_x"],
                "target_y": sample["target_y"],
                "timestamp_ms": sample.get("t"),
                "gaze_x": sample.get("x"),
                "gaze_y": sample.get("y"),
            }
        )

    return pd.DataFrame(rows)


def convert_log_file(json_path, csv_path):
    """Read a JSON gaze log and write it as a CSV recording."""

    with open(json_path, encoding="utf-8") as f:
        log = json.load(f)

    recording = log_to_recording(log)

    csv_path = Path(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    recording.to_csv(csv_path, index=False)

    return csv_path