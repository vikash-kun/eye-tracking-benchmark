import json

import pytest

from src.convert import convert_log_file, log_to_recording
from src.loader import summarize_csv

LOG = {
    "samples": [
        {"t": 0, "target_id": 1, "target_x": 100, "target_y": 100,
         "x": 103, "y": 104},
        {"t": 33, "target_id": 1, "target_x": 100, "target_y": 100,
         "x": 100, "y": 100},
        {"t": 66, "target_id": 1, "target_x": 100, "target_y": 100,
         "x": None, "y": None},
    ]
}


def test_log_becomes_a_recording():
    recording = log_to_recording(LOG)

    assert list(recording.columns) == [
        "target_id", "target_x", "target_y",
        "timestamp_ms", "gaze_x", "gaze_y",
    ]
    assert len(recording) == 3


def test_a_plain_list_of_samples_works():
    assert len(log_to_recording(LOG["samples"])) == 3


def test_null_gaze_becomes_a_lost_sample():
    recording = log_to_recording(LOG)

    assert recording["gaze_x"].isna().tolist() == [False, False, True]


def test_time_is_optional():
    sample = {"target_id": 1, "target_x": 100, "target_y": 100, "x": 1, "y": 2}

    recording = log_to_recording([sample])

    assert recording["timestamp_ms"].isna().all()


def test_empty_log_raises():
    with pytest.raises(ValueError):
        log_to_recording({"samples": []})


def test_sample_without_a_target_raises():
    with pytest.raises(ValueError, match="target_x"):
        log_to_recording([{"target_id": 1, "target_y": 100, "x": 1, "y": 2}])


def test_converted_file_can_be_summarized(tmp_path):
    json_path = tmp_path / "log.json"
    json_path.write_text(json.dumps(LOG), encoding="utf-8")

    csv_path = convert_log_file(json_path, tmp_path / "out" / "webcam.csv")

    result = summarize_csv(csv_path)[0]

    # errors are 5 and 0, and one of three samples is lost
    assert result["accuracy_px"] == pytest.approx(2.5)
    assert result["data_loss"] == pytest.approx(1 / 3)


def test_missing_log_file_raises(tmp_path):
    with pytest.raises(OSError):
        convert_log_file(tmp_path / "missing.json", tmp_path / "out.csv")