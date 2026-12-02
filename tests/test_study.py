import json

import pytest

from src.simulate import DEVICE_PROFILES, simulate_recording
from src.study import (
    SCHEMA_VERSION,
    build_study_result,
    check_study_result,
    run_study,
    write_study_result,
)
from src.thresholds import Thresholds


def write_recordings(folder, names=None):
    folder.mkdir(exist_ok=True)

    for name, profile in DEVICE_PROFILES.items():
        if names is None or name in names:
            simulate_recording(**profile).to_csv(
                folder / f"{name}.csv", index=False
            )


@pytest.fixture
def result(tmp_path):
    write_recordings(tmp_path / "recordings")

    return build_study_result(tmp_path / "recordings")


def test_result_follows_the_format(result):
    assert check_study_result(result) == []
    assert result["schema_version"] == SCHEMA_VERSION


def test_result_lists_every_device(result):
    assert [d["device"] for d in result["devices"]] == [
        "simulated_tracker",
        "simulated_webcam",
    ]


def test_verdicts_match_the_validation(result):
    passed = {d["device"]: d["passed"] for d in result["devices"]}

    assert passed == {"simulated_tracker": True, "simulated_webcam": False}
    assert result["all_passed"] is False


def test_each_device_has_summary_checks_and_targets(result):
    device = result["devices"][0]

    assert device["summary"]["n_targets"] == 5
    assert "accuracy_deg" in device["summary"]
    assert [c["metric"] for c in device["checks"]] == [
        "accuracy_deg", "precision_deg", "data_loss"
    ]
    assert len(device["targets"]) == 5
    assert device["targets"][0]["target_id"] == 1


def test_result_records_the_settings(result):
    assert result["thresholds"]["max_data_loss"] == 0.10
    assert result["screen_setup"]["viewing_distance_cm"] == 60.0


def test_custom_thresholds_are_used(tmp_path):
    write_recordings(tmp_path / "recordings")

    loose = Thresholds(
        max_accuracy_deg=2, max_precision_deg=2, max_data_loss=0.2
    )

    result = build_study_result(tmp_path / "recordings", thresholds=loose)

    assert result["all_passed"] is True
    assert result["thresholds"]["max_accuracy_deg"] == 2


def test_result_is_valid_json_even_when_a_target_failed(tmp_path):
    folder = tmp_path / "recordings"
    folder.mkdir()
    simulate_recording(noise=10, loss_rate=1.0, n_samples=5, seed=1).to_csv(
        folder / "broken.csv", index=False
    )

    result = build_study_result(folder)
    path = write_study_result(result, tmp_path / "study.json")

    loaded = json.loads(path.read_text())

    assert loaded["devices"][0]["passed"] is False
    assert loaded["devices"][0]["summary"]["accuracy_px"] is None


def test_run_study_writes_the_file(tmp_path):
    write_recordings(tmp_path / "recordings")

    run_study(tmp_path / "recordings", tmp_path / "out")

    data = json.loads((tmp_path / "out" / "study_result.json").read_text())

    assert check_study_result(data) == []


def test_check_study_result_reports_problems():
    problems = check_study_result(
        {"schema_version": "0.1", "devices": [{"device": "a"}]}
    )

    assert "unsupported schema_version: 0.1" in problems
    assert "missing key: all_passed" in problems
    assert "devices[0] is missing key: passed" in problems


def test_check_study_result_spots_a_wrong_overall_verdict(result):
    result["all_passed"] = True

    assert "all_passed does not match the devices" in check_study_result(result)