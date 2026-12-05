import sys
from pathlib import Path

import numpy as np
import pytest

from src import webcam
from src.gaze_features import FEATURE_NAMES, N_LANDMARKS
from src.webcam import (
    MODEL_URL,
    check_webcam,
    describe_import_error,
    ensure_model,
    format_check,
    run_check,
    summarize_check,
)


WIDTH, HEIGHT = 640, 480

# pixel positions of a simple face: two eyes 40 px wide, nose in the middle
FACE = {
    33: (200, 200), 133: (240, 200), 468: (220, 200),    # right eye
    362: (400, 200), 263: (440, 200), 473: (420, 200),   # left eye
    1: (320, 260),                                       # nose tip
}


def make_landmarks(points):
    """Build a landmark array (fractions of the image) from pixel points."""

    landmarks = np.zeros((N_LANDMARKS, 3))

    for index, (x, y) in points.items():
        landmarks[index] = (x / WIDTH, y / HEIGHT, 0)

    return landmarks


def fake_downloader(url, destination):
    Path(destination).write_bytes(b"model")


def frames(count):
    return [np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8) for _ in range(count)]


def make_reader(items):
    items = iter(items)

    return lambda: next(items, None)


def test_existing_model_is_not_downloaded_again(tmp_path):
    model = tmp_path / "face_landmarker.task"
    model.write_bytes(b"model")
    calls = []

    path = ensure_model(model, downloader=lambda *args: calls.append(args))

    assert path == model
    assert calls == []


def test_missing_model_is_downloaded_once(tmp_path):
    calls = []

    def downloader(url, destination):
        calls.append((url, Path(destination).name))
        fake_downloader(url, destination)

    model = tmp_path / "models" / "face_landmarker.task"

    path = ensure_model(model, downloader=downloader)

    assert path.exists()
    assert calls == [(MODEL_URL, "face_landmarker.task.part")]
    assert not (tmp_path / "models" / "face_landmarker.task.part").exists()


def test_empty_model_file_is_downloaded_again(tmp_path):
    model = tmp_path / "face_landmarker.task"
    model.write_bytes(b"")

    ensure_model(model, downloader=fake_downloader)

    assert model.read_bytes() == b"model"


def test_failed_download_gives_a_clear_error(tmp_path):
    def failing_downloader(url, destination):
        Path(destination).write_bytes(b"half")
        raise OSError("no internet")

    model = tmp_path / "face_landmarker.task"

    with pytest.raises(OSError, match="no internet") as error:
        ensure_model(model, downloader=failing_downloader)

    assert MODEL_URL in str(error.value)
    assert not model.exists()
    assert not (tmp_path / "face_landmarker.task.part").exists()


def test_summarize_check_counts_and_averages():
    rows = [
        {name: 1.0 for name in FEATURE_NAMES},
        {name: 3.0 for name in FEATURE_NAMES},
    ]

    stats = summarize_check(frames=4, detected=2, elapsed_s=2.0, feature_rows=rows)

    assert stats["detection_rate"] == pytest.approx(0.5)
    assert stats["fps"] == pytest.approx(2.0)
    assert stats["mean_features"]["right_u"] == pytest.approx(2.0)


def test_summarize_check_without_frames():
    stats = summarize_check(frames=0, detected=0, elapsed_s=0.0, feature_rows=[])

    assert stats["detection_rate"] == 0.0
    assert stats["fps"] == 0.0
    assert stats["mean_features"] == {}


def test_run_check_counts_frames_with_a_face():
    landmarks = make_landmarks(FACE)
    answers = iter([landmarks, landmarks, None, landmarks, None])

    stats = run_check(
        seconds=100,
        read_frame=make_reader(frames(5)),
        detect=lambda frame, timestamp_ms: next(answers),
    )

    assert stats["frames"] == 5
    assert stats["detected"] == 3
    assert stats["detection_rate"] == pytest.approx(0.6)
    assert stats["mean_features"]["head_x"] == pytest.approx(0.5)


def test_run_check_stops_when_the_time_is_up():
    ticks = iter(range(1000))

    stats = run_check(
        seconds=3,
        read_frame=lambda: np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8),
        detect=lambda frame, timestamp_ms: None,
        clock=lambda: next(ticks),
    )

    assert 0 < stats["frames"] < 10


def test_run_check_stops_when_the_preview_asks_to_stop():
    shown = []

    def show(frame, landmarks):
        shown.append(landmarks)
        return len(shown) == 2

    stats = run_check(
        seconds=100,
        read_frame=make_reader(frames(10)),
        detect=lambda frame, timestamp_ms: None,
        show=show,
    )

    assert stats["frames"] == 2


def test_run_check_passes_increasing_timestamps():
    stamps = []
    ticks = iter(x / 10 for x in range(1000))

    run_check(
        seconds=0.5,
        read_frame=lambda: np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8),
        detect=lambda frame, timestamp_ms: stamps.append(timestamp_ms),
        clock=lambda: next(ticks),
    )

    assert stamps == sorted(stamps)
    assert len(set(stamps)) == len(stamps)


def test_format_check_with_a_face():
    stats = summarize_check(
        frames=10, detected=9, elapsed_s=1.0,
        feature_rows=[{name: 0.5 for name in FEATURE_NAMES}],
    )

    text = format_check(stats)

    assert "10 (10.0 per second)" in text
    assert "9 frames (90%)" in text
    assert "right_u" in text


def test_format_check_without_a_face_gives_advice():
    stats = summarize_check(frames=10, detected=0, elapsed_s=1.0, feature_rows=[])

    assert "No face was found" in format_check(stats)


def test_check_webcam_without_mediapipe_says_how_to_install_it(monkeypatch):
    monkeypatch.setitem(sys.modules, "mediapipe", None)
    monkeypatch.setitem(sys.modules, "cv2", None)

    with pytest.raises(OSError, match="requirements-webcam.txt"):
        check_webcam()




def test_a_package_that_is_not_installed_gets_the_install_hint():
    error = ModuleNotFoundError("No module named 'mediapipe'", name="mediapipe")

    assert "requirements-webcam.txt" in describe_import_error(error)
    assert "could not be loaded" not in describe_import_error(error)


def test_a_blocked_file_shows_the_real_error():
    error = ImportError(
        "DLL load failed while importing cv2: "
        "An Application Control policy has blocked this file."
    )

    message = describe_import_error(error)

    assert "An Application Control policy has blocked this file" in message
    assert "could not be loaded" in message
    assert "requirements-webcam.txt" in message
    assert "not installed" not in message


def test_check_webcam_reports_a_package_that_fails_to_load(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name in ("cv2", "mediapipe"):
            raise ImportError("DLL load failed: blocked by Application Control")

        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(OSError, match="blocked by Application Control"):
        check_webcam()        