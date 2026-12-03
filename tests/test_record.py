import sys

import pytest

from src import record
from src.loader import load_gaze_csv, summarize_csv
from src.record import MouseRecorder, check_timing, record_session

TARGETS = [(100, 100), (500, 350)]


def test_samples_during_the_settle_time_are_skipped():
    recorder = MouseRecorder(TARGETS, settle_ms=500)
    recorder.start_target(0)

    kept_early = recorder.add_sample((90, 90), 100, since_target_ms=100)
    kept_late = recorder.add_sample((101, 99), 600, since_target_ms=600)

    assert kept_early is False
    assert kept_late is True
    assert len(recorder.rows) == 1


def test_rows_carry_the_current_target():
    recorder = MouseRecorder(TARGETS, settle_ms=0)

    recorder.start_target(0)
    recorder.add_sample((101, 102), 10, 10)
    recorder.start_target(1)
    recorder.add_sample((503, 351), 2510, 10)

    first, second = recorder.rows

    assert (first["target_id"], first["target_x"], first["target_y"]) == (
        1, 100, 100
    )
    assert (second["target_id"], second["target_x"], second["target_y"]) == (
        2, 500, 350
    )
    assert (second["gaze_x"], second["gaze_y"]) == (503, 351)


def test_pointer_outside_the_window_is_a_lost_sample():
    recorder = MouseRecorder(TARGETS, settle_ms=0)
    recorder.start_target(0)

    recorder.add_sample(None, 10, 10)

    df = recorder.to_dataframe()

    assert df["gaze_x"].isna().all()
    assert df["gaze_y"].isna().all()


def test_adding_a_sample_needs_a_target():
    recorder = MouseRecorder(TARGETS)

    with pytest.raises(ValueError):
        recorder.add_sample((1, 1), 0, 1000)


def test_empty_recording_raises():
    with pytest.raises(ValueError):
        MouseRecorder(TARGETS).to_dataframe()


def test_recording_has_the_columns_of_the_loader():
    recorder = MouseRecorder(TARGETS, settle_ms=0)
    recorder.start_target(0)
    recorder.add_sample((101, 102), 10.4, 10)

    df = recorder.to_dataframe()

    assert list(df.columns) == [
        "target_id", "target_x", "target_y",
        "timestamp_ms", "gaze_x", "gaze_y",
    ]
    assert df["timestamp_ms"].iloc[0] == 10


@pytest.mark.parametrize(
    "duration_ms, settle_ms, rate_hz",
    [
        (1000, 1000, 30),
        (500, 1000, 30),
        (1000, -1, 30),
        (1000, 500, 0),
    ],
)
def test_invalid_timing_raises(duration_ms, settle_ms, rate_hz):
    with pytest.raises(ValueError):
        check_timing(duration_ms, settle_ms, rate_hz)


def test_recording_can_be_loaded_and_summarized(tmp_path):
    recorder = MouseRecorder(TARGETS, settle_ms=0)

    for index, (x, y) in enumerate(TARGETS):
        recorder.start_target(index)
        for step in range(5):
            # the pointer rests 3 px right and 4 px below every target
            recorder.add_sample((x + 3, y + 4), step * 33, step * 33)

    path = tmp_path / "mouse.csv"
    recorder.to_dataframe().to_csv(path, index=False)

    assert len(load_gaze_csv(path)) == 10

    for result in summarize_csv(path):
        assert result["accuracy_px"] == pytest.approx(5.0)
        assert result["precision_px"] == pytest.approx(0.0)


def test_record_session_saves_the_recording(tmp_path, monkeypatch):
    recorder = MouseRecorder(TARGETS, settle_ms=0)
    recorder.start_target(0)
    recorder.add_sample((101, 101), 0, 0)
    seen = {}

    def fake_run_recording(duration_ms, settle_ms, rate_hz):
        seen.update(duration_ms=duration_ms, settle_ms=settle_ms, rate_hz=rate_hz)
        return recorder.to_dataframe()

    monkeypatch.setattr(record, "run_recording", fake_run_recording)

    path = record_session(
        tmp_path / "out" / "mouse.csv",
        duration_ms=2000, settle_ms=300, rate_hz=20,
    )

    assert path.exists()
    assert seen == {"duration_ms": 2000, "settle_ms": 300, "rate_hz": 20}


def test_invalid_timing_is_rejected_before_a_window_opens(tmp_path):
    with pytest.raises(ValueError):
        record_session(tmp_path / "mouse.csv", duration_ms=100, settle_ms=500)


def test_missing_tkinter_is_a_clear_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "tkinter", None)
    monkeypatch.delitem(sys.modules, "src.target", raising=False)

    with pytest.raises(OSError, match="tkinter"):
        record.run_recording()