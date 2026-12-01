"""Check each device against pass/fail limits and export the verdicts."""

import json
import math
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.angle import DEFAULT_SETUP
from src.compare import compare_devices, devices_from_folder
from src.export import export_csv
from src.thresholds import DEFAULT_THRESHOLDS


PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = PROJECT_ROOT / "examples"
DATA_DIR = PROJECT_ROOT / "data"

# each metric that is checked, and the threshold it is compared with
CHECKS = [
    ("accuracy_deg", "max_accuracy_deg"),
    ("precision_deg", "max_precision_deg"),
    ("data_loss", "max_data_loss"),
]


def _is_missing(value):
    return value is None or math.isnan(value)


def check_device(row, thresholds=DEFAULT_THRESHOLDS):
    """
    Check one device against the limits.

    A device passes when every metric is at or below its limit.
    A metric with no value (every sample was lost) counts as a failure.

    Args:
        row: dict with device, accuracy_deg, precision_deg and data_loss

    Returns:
        dict: the device name, an overall passed flag and the single checks
    """

    checks = []

    for metric, limit_name in CHECKS:
        value = row[metric]
        limit = getattr(thresholds, limit_name)
        missing = _is_missing(value)

        checks.append(
            {
                "metric": metric,
                "value": None if missing else float(value),
                "limit": limit,
                "passed": (not missing) and bool(value <= limit),
            }
        )

    return {
        "device": row["device"],
        "passed": all(check["passed"] for check in checks),
        "checks": checks,
    }


def validate_devices(comparison, thresholds=DEFAULT_THRESHOLDS):
    """Check every device in a comparison table (see compare_devices)."""

    return [
        check_device(row, thresholds)
        for row in comparison.to_dict("records")
    ]


def verdicts_to_dataframe(verdicts):
    """Flatten the verdicts into a table with one row per device."""

    rows = []

    for verdict in verdicts:
        row = {"device": verdict["device"], "passed": verdict["passed"]}

        for check in verdict["checks"]:
            row[check["metric"]] = check["value"]
            row[f"{check['metric']}_ok"] = check["passed"]

        rows.append(row)

    return pd.DataFrame(rows)


def _format_value(metric, value):
    if value is None:
        return "n/a"

    if metric == "data_loss":
        return f"{value * 100:.1f}%"

    return f"{value:.2f}"


def format_verdicts(verdicts):
    """Turn the verdicts into readable text."""

    lines = []

    for verdict in verdicts:
        lines.append(
            f"{verdict['device']}: {'PASS' if verdict['passed'] else 'FAIL'}"
        )

        for check in verdict["checks"]:
            lines.append(
                f"  {check['metric']:<14}"
                f"{_format_value(check['metric'], check['value']):>8}"
                f"  (limit {_format_value(check['metric'], check['limit'])})"
                f"  {'ok' if check['passed'] else 'FAILED'}"
            )

    passed = sum(1 for verdict in verdicts if verdict["passed"])

    lines.append("")
    lines.append(
        f"{len(verdicts)} devices checked: "
        f"{passed} passed, {len(verdicts) - passed} failed."
    )

    return "\n".join(lines)


def write_validation_json(verdicts, path, metadata=None):
    """Write the verdicts and the settings they were made with to JSON."""

    payload = {
        "metadata": {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            **(metadata or {}),
        },
        "all_passed": all(verdict["passed"] for verdict in verdicts),
        "devices": verdicts,
    }

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    return path


def run_validation(
    folder=EXAMPLES_DIR,
    out_dir=DATA_DIR,
    thresholds=DEFAULT_THRESHOLDS,
    setup=DEFAULT_SETUP
):
    """
    Validate every recording in a folder and export the verdicts.

    Writes validation.csv and validation.json into out_dir.

    Returns:
        list: one verdict per device
    """

    comparison = compare_devices(devices_from_folder(folder, setup))
    verdicts = validate_devices(comparison, thresholds)

    out_dir = Path(out_dir)

    export_csv(verdicts_to_dataframe(verdicts), out_dir / "validation.csv")
    write_validation_json(
        verdicts,
        out_dir / "validation.json",
        metadata={
            "source": str(folder),
            "thresholds": asdict(thresholds),
            "screen_setup": asdict(setup),
        },
    )

    return verdicts