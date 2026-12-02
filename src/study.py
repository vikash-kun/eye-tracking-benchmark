"""
Build one study result file that summarizes a benchmark for RUXAILAB.

The result holds the settings, the pass/fail verdict for every device,
and the numbers behind each verdict, in one JSON file. Use all_passed
as a pre-study validation gate, or show the per-device and per-target
numbers as the results of a study.
"""

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from src.angle import DEFAULT_SETUP
from src.compare import compare_devices, devices_from_folder
from src.thresholds import DEFAULT_THRESHOLDS
from src.validate import validate_devices


PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = PROJECT_ROOT / "examples"
DATA_DIR = PROJECT_ROOT / "data"

SCHEMA_VERSION = "1.0"

REQUIRED_KEYS = [
    "schema_version",
    "generated_at",
    "source",
    "screen_setup",
    "thresholds",
    "all_passed",
    "devices",
]

REQUIRED_DEVICE_KEYS = ["device", "passed", "summary", "checks", "targets"]


def _json_safe(value):
    """Replace NaN with None so the file is valid JSON."""

    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}

    if isinstance(value, list):
        return [_json_safe(item) for item in value]

    if isinstance(value, float) and value != value:
        return None

    return value


def build_study_result(
    folder=EXAMPLES_DIR,
    thresholds=DEFAULT_THRESHOLDS,
    setup=DEFAULT_SETUP
):
    """
    Benchmark every recording in a folder and describe the outcome.

    Returns:
        dict: the study result (see docs/RUXAILAB.md for the format)
    """

    devices = devices_from_folder(folder, setup)
    comparison = compare_devices(devices)
    verdicts = validate_devices(comparison, thresholds)

    entries = []

    for summary, verdict in zip(comparison.to_dict("records"), verdicts):
        name = summary.pop("device")

        entries.append(
            {
                "device": name,
                "passed": verdict["passed"],
                "summary": summary,
                "checks": verdict["checks"],
                "targets": devices[name],
            }
        )

    result = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": str(folder),
        "screen_setup": asdict(setup),
        "thresholds": asdict(thresholds),
        "all_passed": all(entry["passed"] for entry in entries),
        "devices": entries,
    }

    return _json_safe(result)


def check_study_result(result):
    """
    Check that a study result follows the format.

    Returns:
        list: a message for every problem found (empty means valid)
    """

    problems = [
        f"missing key: {key}" for key in REQUIRED_KEYS if key not in result
    ]

    if result.get("schema_version") != SCHEMA_VERSION:
        problems.append(
            f"unsupported schema_version: {result.get('schema_version')}"
        )

    devices = result.get("devices", [])

    for index, device in enumerate(devices):
        for key in REQUIRED_DEVICE_KEYS:
            if key not in device:
                problems.append(f"devices[{index}] is missing key: {key}")

    if "all_passed" in result and all("passed" in d for d in devices):
        if result["all_passed"] != all(d["passed"] for d in devices):
            problems.append("all_passed does not match the devices")

    return problems


def write_study_result(result, path):
    """Write a study result to a JSON file and return the path."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, allow_nan=False)

    return path


def run_study(
    folder=EXAMPLES_DIR,
    out_dir=DATA_DIR,
    thresholds=DEFAULT_THRESHOLDS,
    setup=DEFAULT_SETUP
):
    """
    Build the study result for a folder and write study_result.json.

    Returns:
        dict: the study result
    """

    result = build_study_result(folder, thresholds, setup)

    write_study_result(result, Path(out_dir) / "study_result.json")

    return result