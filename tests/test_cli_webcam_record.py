from src import webcam_record
from src.cli import main
from src.record import MouseRecorder
from src.run_benchmark import TARGETS


def fake_recording():
    recorder = MouseRecorder(TARGETS, settle_ms=0)

    for index, (x, y) in enumerate(TARGETS):
        recorder.start_target(index)
        for step in range(4):
            recorder.add_sample((x + 3, y + 4), step * 33, step * 33)

    return recorder.to_dataframe()


def fake_session(seen=None):
    def session(csv_path, **kwargs):
        if seen is not None:
            seen["csv"] = csv_path
            seen.update(kwargs)
        fake_recording().to_csv(csv_path, index=False)
        return csv_path

    return session


def test_webcam_record_saves_and_summarizes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(webcam_record, "record_webcam_session", fake_session())
    csv_path = tmp_path / "my_webcam.csv"

    code = main(["webcam-record", str(csv_path)])

    lines = capsys.readouterr().out.strip().splitlines()

    assert code == 0
    assert csv_path.exists()
    assert lines[0].startswith("Wrote")
    assert len([line for line in lines if line.startswith("Target")]) == 5
    assert "accuracy=5.00px" in lines[1]


def test_webcam_record_passes_the_options_on(tmp_path, monkeypatch, capsys):
    seen = {}
    monkeypatch.setattr(webcam_record, "record_webcam_session", fake_session(seen))

    main(
        [
            "webcam-record", str(tmp_path / "w.csv"),
            "--calibration", "mine.json",
            "--camera", "1",
            "--model", "my.task",
            "--duration-ms", "3000",
            "--settle-ms", "900",
            "--rate-hz", "20",
        ]
    )

    assert seen["calibration_path"] == "mine.json"
    assert seen["camera_index"] == 1
    assert seen["model_path"] == "my.task"
    assert (seen["duration_ms"], seen["settle_ms"], seen["rate_hz"]) == (
        3000, 900, 20
    )


def test_webcam_record_defaults(tmp_path, monkeypatch, capsys):
    seen = {}
    monkeypatch.setattr(webcam_record, "record_webcam_session", fake_session(seen))

    main(["webcam-record", str(tmp_path / "w.csv")])

    assert seen["calibration_path"].replace("\\", "/").endswith(
        "data/calibration.json"
    )
    assert seen["camera_index"] == 0
    assert (seen["duration_ms"], seen["settle_ms"], seen["rate_hz"]) == (
        2500, 700, 30
    )


def test_webcam_record_uses_the_screen_options_for_degrees(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(webcam_record, "record_webcam_session", fake_session())

    main(["webcam-record", str(tmp_path / "a.csv")])
    near = capsys.readouterr().out.replace(str(tmp_path), "")

    main(["webcam-record", str(tmp_path / "a.csv"), "--viewing-distance-cm", "120"])
    far = capsys.readouterr().out.replace(str(tmp_path), "")

    assert near != far


def test_a_missing_calibration_is_a_friendly_error(tmp_path, capsys):
    code = main(
        [
            "webcam-record", str(tmp_path / "w.csv"),
            "--calibration", str(tmp_path / "missing.json"),
        ]
    )

    assert code == 1
    assert "python -m src calibrate" in capsys.readouterr().err


def test_bad_timing_is_a_friendly_error(tmp_path, capsys):
    code = main(
        [
            "webcam-record", str(tmp_path / "w.csv"),
            "--duration-ms", "100",
            "--settle-ms", "500",
        ]
    )

    assert code == 1
    assert "error:" in capsys.readouterr().err