from src import calibrate
from src.calibration import CALIBRATION_POINTS, CalibrationRecorder
from src.cli import main


def features_for(position):
    x, y = position
    u = (x - 500) / 1000 * 0.4
    v = (y - 350) / 700 * 0.3

    return {
        "right_u": u, "right_v": v, "left_u": u, "left_v": v,
        "head_x": 0.5, "head_y": 0.5, "head_scale": 0.14,
    }


def fake_result():
    recorder = CalibrationRecorder(CALIBRATION_POINTS, settle_ms=0)

    for index, point in enumerate(recorder.points):
        recorder.start_point(index)
        for step in range(20):
            recorder.add_sample(features_for(point), 1000 + step)

    return recorder.fit(ridge=1e-6)


def test_calibrate_prints_the_result_and_the_file(monkeypatch, capsys):
    monkeypatch.setattr(
        calibrate, "calibrate_session",
        lambda *args, **kwargs: (fake_result(), "data/calibration.json"),
    )

    code = main(["calibrate"])

    output = capsys.readouterr().out

    assert code == 0
    assert "Points calibrated:     12" in output
    assert "Calibration saved to data/calibration.json" in output


def test_calibrate_passes_the_options_on(monkeypatch, capsys):
    seen = {}

    def fake_session(out_path, **kwargs):
        seen["out"] = out_path
        seen.update(kwargs)
        return fake_result(), out_path

    monkeypatch.setattr(calibrate, "calibrate_session", fake_session)

    main(
        [
            "calibrate",
            "--out", "mine.json",
            "--camera", "1",
            "--model", "my.task",
            "--duration-ms", "3000",
            "--settle-ms", "900",
        ]
    )

    assert seen == {
        "out": "mine.json",
        "camera_index": 1,
        "model_path": "my.task",
        "duration_ms": 3000,
        "settle_ms": 900,
    }


def test_calibrate_defaults(monkeypatch, capsys):
    seen = {}

    def fake_session(out_path, **kwargs):
        seen["out"] = out_path
        seen.update(kwargs)
        return fake_result(), out_path

    monkeypatch.setattr(calibrate, "calibrate_session", fake_session)

    main(["calibrate"])

    assert seen["out"].replace("\\", "/").endswith("data/calibration.json")
    assert seen["camera_index"] == 0
    assert seen["duration_ms"] == 2000
    assert seen["settle_ms"] == 700


def test_calibrate_uses_the_screen_options_for_degrees(monkeypatch, capsys):
    result = {
        "kept": [20] * 12,
        "missed": [0] * 12,
        "train_error_px": 100.0,
        "held_out_error_px": 200.0,
    }

    monkeypatch.setattr(
        calibrate, "calibrate_session",
        lambda *args, **kwargs: (result, "x.json"),
    )

    main(["calibrate"])
    near = capsys.readouterr().out

    main(["calibrate", "--viewing-distance-cm", "120"])
    far = capsys.readouterr().out

    assert near != far


def test_a_problem_is_a_friendly_error(monkeypatch, capsys):
    def broken(*args, **kwargs):
        raise ValueError(
            "the face was found in too few frames at point(s) 3. Sit closer"
        )

    monkeypatch.setattr(calibrate, "calibrate_session", broken)

    code = main(["calibrate"])

    assert code == 1
    assert "error: the face was found in too few frames" in capsys.readouterr().err