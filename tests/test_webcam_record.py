import contextlib
import sys

import pytest

from src import webcam_record
from src.calibration import (
    CALIBRATION_POINTS,
    fit_gaze_model,
    save_model,
)
from src.loader import load_gaze_csv, summarize_csv
from src.record import MouseRecorder
from src.run_benchmark import TARGETS
from src.webcam_record import (
    load_calibration,
    make_position_reader,
    record_webcam_session,
    run_targets,
)


def features_for(position):
    x, y = position
    u = (x - 500) / 1000 * 0.4
    v = (y - 350) / 700 * 0.3

    return {
        "right_u": u, "right_v": v, "left_u": u, "left_v": v,
        "head_x": 0.5, "head_y": 0.5, "head_scale": 0.14,
    }


def make_model():
    samples = [features_for(p) for p in CALIBRATION_POINTS for _ in range(10)]
    positions = [p for p in CALIBRATION_POINTS for _ in range(10)]

    return fit_gaze_model(samples, positions, ridge=1e-6)


def fake_recording(per_target=4):
    recorder = MouseRecorder(TARGETS, settle_ms=0)

    for index, (x, y) in enumerate(TARGETS):
        recorder.start_target(index)
        for step in range(per_target):
            recorder.add_sample((x + 3, y + 4), step * 33, step * 33)

    return recorder.to_dataframe()


def test_positions_come_from_the_model():
    reader = make_position_reader(lambda: features_for((500, 350)), make_model())

    x, y = reader()

    assert (x, y) == (500, 350)
    assert isinstance(x, int) and isinstance(y, int)


def test_no_face_gives_no_position():
    reader = make_position_reader(lambda: None, make_model())

    assert reader() is None


def test_missing_calibration_says_what_to_do(tmp_path):
    with pytest.raises(OSError, match="python -m src calibrate"):
        load_calibration(tmp_path / "calibration.json")


def test_a_saved_calibration_can_be_loaded(tmp_path):
    path = save_model(make_model(), tmp_path / "calibration.json")

    model = load_calibration(path)

    x, y = model.predict(features_for((300, 200)))

    assert x == pytest.approx(300, abs=2)
    assert y == pytest.approx(200, abs=2)


def test_session_saves_a_recording_that_can_be_summarized(tmp_path, monkeypatch):
    calibration = save_model(make_model(), tmp_path / "calibration.json")
    seen = {}

    @contextlib.contextmanager
    def fake_open_tracker(camera_index, model_path):
        seen["camera"] = camera_index
        seen["model"] = model_path
        yield type(
            "FakeTracker", (),
            {"read_features": lambda self: features_for((500, 350))},
        )()

    def fake_run_targets(read_position, duration_ms, settle_ms, rate_hz):
        seen["position"] = read_position()
        seen["timing"] = (duration_ms, settle_ms, rate_hz)
        return fake_recording()

    monkeypatch.setattr("src.tracker.open_tracker", fake_open_tracker)
    monkeypatch.setattr(webcam_record, "run_targets", fake_run_targets)

    path = record_webcam_session(
        tmp_path / "out" / "my_webcam.csv",
        calibration_path=calibration,
        camera_index=1,
        model_path="my.task",
        duration_ms=3000,
        settle_ms=800,
        rate_hz=20,
    )

    assert path.exists()
    assert len(load_gaze_csv(path)) == 5 * 4
    assert len(summarize_csv(path)) == 5
    assert seen["camera"] == 1
    assert seen["model"] == "my.task"
    assert seen["timing"] == (3000, 800, 20)
    assert seen["position"] == (500, 350)


def test_missing_calibration_is_found_before_the_camera_opens(tmp_path, monkeypatch):
    def must_not_open(*args, **kwargs):
        raise AssertionError("the camera should not be opened")

    monkeypatch.setattr("src.tracker.open_tracker", must_not_open)

    with pytest.raises(OSError, match="calibrate"):
        record_webcam_session(
            tmp_path / "my_webcam.csv",
            calibration_path=tmp_path / "missing.json",
        )


def test_bad_timing_is_found_before_anything_else(tmp_path):
    with pytest.raises(ValueError):
        record_webcam_session(
            tmp_path / "my_webcam.csv",
            calibration_path=tmp_path / "missing.json",
            duration_ms=100,
            settle_ms=500,
        )


def test_run_targets_rejects_bad_timing_before_a_window_opens():
    with pytest.raises(ValueError):
        run_targets(lambda: None, duration_ms=100, settle_ms=500)


def test_run_targets_without_tkinter_is_a_clear_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "tkinter", None)
    monkeypatch.delitem(sys.modules, "src.target", raising=False)

    with pytest.raises(OSError, match="tkinter"):
        run_targets(lambda: None)