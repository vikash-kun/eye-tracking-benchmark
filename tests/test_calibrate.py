import contextlib
import sys

import pytest

from src import calibrate
from src.calibrate import (
    calibrate_session,
    format_calibration,
    run_calibration,
)
from src.calibration import CALIBRATION_POINTS, CalibrationRecorder, load_model


def features_for(position):
    x, y = position
    u = (x - 500) / 1000 * 0.4
    v = (y - 350) / 700 * 0.3

    return {
        "right_u": u, "right_v": v, "left_u": u, "left_v": v,
        "head_x": 0.5, "head_y": 0.5, "head_scale": 0.14,
    }


def filled_recorder(per_point=20):
    recorder = CalibrationRecorder(CALIBRATION_POINTS, settle_ms=0)

    for index, point in enumerate(recorder.points):
        recorder.start_point(index)
        for step in range(per_point):
            recorder.add_sample(features_for(point), 1000 + step)

    return recorder


def test_format_calibration_shows_counts_and_errors():
    result = filled_recorder().fit(ridge=1e-6)

    text = format_calibration(result)

    assert "Points calibrated:     12" in text
    assert "Samples per point:     20 to 20" in text
    assert "Frames with no face:   0" in text
    assert "deg" in text
    assert "cautious estimate" in text


def test_calibrate_session_saves_a_working_model(tmp_path, monkeypatch):
    seen = {}

    @contextlib.contextmanager
    def fake_open_tracker(camera_index, model_path):
        seen["camera"] = camera_index
        seen["model"] = model_path
        yield type("FakeTracker", (), {"read_features": lambda self: None})()

    def fake_run_calibration(read_features, duration_ms, settle_ms):
        seen["timing"] = (duration_ms, settle_ms)
        return filled_recorder()

    monkeypatch.setattr("src.tracker.open_tracker", fake_open_tracker)
    monkeypatch.setattr(calibrate, "run_calibration", fake_run_calibration)

    result, path = calibrate_session(
        tmp_path / "out" / "calibration.json",
        camera_index=2,
        model_path="my.task",
        duration_ms=1500,
        settle_ms=500,
    )

    model = load_model(path)
    x, y = model.predict(features_for((500, 350)))

    assert seen == {"camera": 2, "model": "my.task", "timing": (1500, 500)}
    assert x == pytest.approx(500, abs=5)
    assert y == pytest.approx(350, abs=5)
    assert result["train_error_px"] < 5


def test_calibrate_session_stops_when_a_point_has_too_few_samples(
    tmp_path, monkeypatch
):
    @contextlib.contextmanager
    def fake_open_tracker(camera_index, model_path):
        yield type("FakeTracker", (), {"read_features": lambda self: None})()

    def fake_run_calibration(read_features, duration_ms, settle_ms):
        recorder = CalibrationRecorder(CALIBRATION_POINTS, settle_ms=0)
        recorder.start_point(0)
        recorder.add_sample(features_for((60, 60)), 1000)
        return recorder

    monkeypatch.setattr("src.tracker.open_tracker", fake_open_tracker)
    monkeypatch.setattr(calibrate, "run_calibration", fake_run_calibration)

    with pytest.raises(ValueError, match="too few frames"):
        calibrate_session(tmp_path / "calibration.json")

    assert not (tmp_path / "calibration.json").exists()


def test_invalid_timing_is_rejected_before_a_window_opens():
    with pytest.raises(ValueError):
        run_calibration(lambda: None, duration_ms=100, settle_ms=500)


def test_missing_tkinter_is_a_clear_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "tkinter", None)
    monkeypatch.delitem(sys.modules, "src.target", raising=False)

    with pytest.raises(OSError, match="tkinter"):
        run_calibration(lambda: None)