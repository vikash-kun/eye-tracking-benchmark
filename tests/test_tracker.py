import numpy as np
import pytest

from src.gaze_features import N_LANDMARKS
from src.tracker import Tracker

WIDTH, HEIGHT = 640, 480


def make_landmarks():
    landmarks = np.zeros((N_LANDMARKS, 3))

    for index, (x, y) in {
        33: (200, 200), 133: (240, 200), 468: (220, 200),
        362: (400, 200), 263: (440, 200), 473: (420, 200),
        1: (320, 260),
    }.items():
        landmarks[index] = (x / WIDTH, y / HEIGHT, 0)

    return landmarks


def frame():
    return np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)


def test_features_come_from_the_landmarks():
    tracker = Tracker(lambda: frame(), lambda f, t: make_landmarks())

    features = tracker.read_features()

    assert features["right_u"] == pytest.approx(0.0)
    assert features["head_x"] == pytest.approx(0.5)


def test_no_face_gives_none():
    tracker = Tracker(lambda: frame(), lambda f, t: None)

    assert tracker.read_features() is None


def test_missing_frame_raises():
    tracker = Tracker(lambda: None, lambda f, t: None)

    with pytest.raises(OSError, match="stopped delivering frames"):
        tracker.read_features()


def test_timestamps_always_increase_even_if_the_clock_stands_still():
    stamps = []
    tracker = Tracker(
        lambda: frame(),
        lambda f, t: stamps.append(t),
        clock=lambda: 5.0,
    )

    for _ in range(4):
        tracker.read_features()

    assert stamps == [0, 1, 2, 3]


def test_timestamps_follow_the_clock():
    stamps = []
    times = iter([0.0, 0.1, 0.25, 0.5])
    tracker = Tracker(
        lambda: frame(),
        lambda f, t: stamps.append(t),
        clock=lambda: next(times),
    )

    for _ in range(3):
        tracker.read_features()

    assert stamps == [100, 250, 500]


def test_opening_a_tracker_without_mediapipe_says_how_to_install_it(monkeypatch):
    import sys

    from src.tracker import open_tracker

    monkeypatch.setitem(sys.modules, "mediapipe", None)
    monkeypatch.setitem(sys.modules, "cv2", None)

    with pytest.raises(OSError, match="requirements-webcam.txt"):
        with open_tracker():
            pass