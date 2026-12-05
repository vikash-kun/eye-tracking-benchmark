import sys

from src import webcam
from src.cli import main
from src.webcam import summarize_check
from src.gaze_features import FEATURE_NAMES


def stats(detected):
    rows = [{name: 0.1 for name in FEATURE_NAMES}] * detected

    return summarize_check(frames=10, detected=detected, elapsed_s=1.0,
                           feature_rows=rows)


def test_webcam_check_prints_the_result(monkeypatch, capsys):
    monkeypatch.setattr(webcam, "check_webcam", lambda **kwargs: stats(8))

    code = main(["webcam-check"])

    assert code == 0
    assert "Face found in:    8 frames (80%)" in capsys.readouterr().out


def test_webcam_check_fails_when_no_face_was_found(monkeypatch, capsys):
    monkeypatch.setattr(webcam, "check_webcam", lambda **kwargs: stats(0))

    code = main(["webcam-check"])

    assert code == 1
    assert "No face was found" in capsys.readouterr().out


def test_webcam_check_passes_the_options_on(monkeypatch, capsys):
    seen = {}

    def fake_check_webcam(**kwargs):
        seen.update(kwargs)
        return stats(5)

    monkeypatch.setattr(webcam, "check_webcam", fake_check_webcam)

    main(
        [
            "webcam-check",
            "--seconds", "10",
            "--camera", "1",
            "--no-preview",
            "--model", "my_model.task",
        ]
    )

    assert seen == {
        "seconds": 10,
        "camera_index": 1,
        "preview": False,
        "model_path": "my_model.task",
    }


def test_the_preview_is_on_by_default(monkeypatch, capsys):
    seen = {}

    def fake_check_webcam(**kwargs):
        seen.update(kwargs)
        return stats(5)

    monkeypatch.setattr(webcam, "check_webcam", fake_check_webcam)

    main(["webcam-check"])

    assert seen["preview"] is True
    assert seen["camera_index"] == 0
    assert seen["seconds"] == 5


def test_a_camera_problem_is_a_friendly_error(monkeypatch, capsys):
    def broken(**kwargs):
        raise OSError("could not open camera 0")

    monkeypatch.setattr(webcam, "check_webcam", broken)

    code = main(["webcam-check"])

    assert code == 1
    assert "error: could not open camera 0" in capsys.readouterr().err


def test_missing_mediapipe_is_a_friendly_error(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "mediapipe", None)
    monkeypatch.setitem(sys.modules, "cv2", None)

    code = main(["webcam-check"])

    assert code == 1
    assert "requirements-webcam.txt" in capsys.readouterr().err