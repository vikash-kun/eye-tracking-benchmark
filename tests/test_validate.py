import json

import pytest

from src.compare import compare_devices
from src.simulate import DEVICE_PROFILES, simulate_recording
from src.thresholds import DEFAULT_THRESHOLDS, Thresholds
from src.validate import (
    check_device,
    format_verdicts,
    run_validation,
    validate_devices,
    verdicts_to_dataframe,
)

LIMITS = Thresholds(
    max_accuracy_deg=1.0, max_precision_deg=0.5, max_data_loss=0.10
)


def make_row(accuracy=0.5, precision=0.2, data_loss=0.05, device="a"):
    return {
        "device": device,
        "accuracy_deg": accuracy,
        "precision_deg": precision,
        "data_loss": data_loss,
    }


def write_recordings(folder):
    for name, profile in DEVICE_PROFILES.items():
        simulate_recording(**profile).to_csv(folder / f"{name}.csv", index=False)


def test_default_thresholds():
    assert DEFAULT_THRESHOLDS.max_accuracy_deg == 1.0
    assert DEFAULT_THRESHOLDS.max_precision_deg == 1.0
    assert DEFAULT_THRESHOLDS.max_data_loss == 0.10


@pytest.mark.parametrize(
    "values",
    [
        {"max_accuracy_deg": 0},
        {"max_precision_deg": -1},
        {"max_data_loss": 1.5},
        {"max_data_loss": -0.1},
    ],
)
def test_invalid_thresholds_raise(values):
    with pytest.raises(ValueError):
        Thresholds(**values)


def test_device_within_all_limits_passes():
    verdict = check_device(make_row(), LIMITS)

    assert verdict["passed"] is True
    assert all(check["passed"] for check in verdict["checks"])


def test_one_failed_check_fails_the_device():
    verdict = check_device(make_row(accuracy=1.5), LIMITS)

    assert verdict["passed"] is False

    failed = [c["metric"] for c in verdict["checks"] if not c["passed"]]

    assert failed == ["accuracy_deg"]


def test_a_value_exactly_at_the_limit_passes():
    verdict = check_device(make_row(accuracy=1.0, data_loss=0.10), LIMITS)

    assert verdict["passed"] is True


def test_missing_values_fail():
    verdict = check_device(
        make_row(accuracy=None, precision=float("nan")), LIMITS
    )

    assert verdict["passed"] is False
    assert verdict["checks"][0]["value"] is None
    assert verdict["checks"][1]["value"] is None


def test_each_check_records_value_and_limit():
    check = check_device(make_row(accuracy=0.4), LIMITS)["checks"][0]

    assert check == {
        "metric": "accuracy_deg",
        "value": 0.4,
        "limit": 1.0,
        "passed": True,
    }


def test_validate_devices_checks_every_row():
    result = {
        "accuracy_px": 10, "accuracy_deg": 0.2,
        "precision_px": 4, "precision_deg": 0.1,
        "n_samples": 10, "n_valid": 10,
    }
    bad = dict(result, accuracy_deg=3.0)
    comparison = compare_devices({"good": [result], "bad": [bad]})

    verdicts = validate_devices(comparison, LIMITS)

    assert [v["device"] for v in verdicts] == ["good", "bad"]
    assert [v["passed"] for v in verdicts] == [True, False]


def test_verdicts_to_dataframe_has_one_row_per_device():
    verdicts = [
        check_device(make_row(device="a"), LIMITS),
        check_device(make_row(device="b", accuracy=2.0), LIMITS),
    ]

    table = verdicts_to_dataframe(verdicts)

    assert list(table["device"]) == ["a", "b"]
    assert list(table["passed"]) == [True, False]
    assert list(table["accuracy_deg_ok"]) == [True, False]


def test_format_verdicts_shows_the_result():
    verdicts = [
        check_device(make_row(device="good"), LIMITS),
        check_device(make_row(device="bad", accuracy=2.0), LIMITS),
    ]

    text = format_verdicts(verdicts)

    assert "good: PASS" in text
    assert "bad: FAIL" in text
    assert "FAILED" in text
    assert "2 devices checked: 1 passed, 1 failed." in text


def test_run_validation_on_the_example_recordings(tmp_path):
    recordings = tmp_path / "recordings"
    recordings.mkdir()
    write_recordings(recordings)

    verdicts = run_validation(recordings, tmp_path / "out")

    by_device = {v["device"]: v["passed"] for v in verdicts}

    assert by_device == {"simulated_tracker": True, "simulated_webcam": False}


def test_run_validation_writes_csv_and_json(tmp_path):
    recordings = tmp_path / "recordings"
    recordings.mkdir()
    write_recordings(recordings)

    run_validation(recordings, tmp_path / "out", thresholds=LIMITS)

    assert (tmp_path / "out" / "validation.csv").exists()

    data = json.loads((tmp_path / "out" / "validation.json").read_text())

    assert data["all_passed"] is False
    assert data["metadata"]["thresholds"]["max_precision_deg"] == 0.5
    assert data["metadata"]["screen_setup"]["viewing_distance_cm"] == 60.0
    assert len(data["devices"]) == 2
    assert data["devices"][0]["checks"][0]["metric"] == "accuracy_deg"