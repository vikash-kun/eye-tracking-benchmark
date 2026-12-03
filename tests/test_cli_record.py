from src import record
from src.cli import main
from src.record import MouseRecorder

TARGETS = [(100, 100), (500, 350)]


def fake_recording():
    recorder = MouseRecorder(TARGETS, settle_ms=0)

    for index, (x, y) in enumerate(TARGETS):
        recorder.start_target(index)
        for step in range(4):
            recorder.add_sample((x + 3, y + 4), step * 33, step * 33)

    return recorder.to_dataframe()


def test_record_saves_and_summarizes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(record, "run_recording", lambda **kwargs: fake_recording())
    csv_path = tmp_path / "mouse.csv"

    code = main(["record", str(csv_path)])

    lines = capsys.readouterr().out.strip().splitlines()

    assert code == 0
    assert csv_path.exists()
    assert lines[0].startswith("Wrote")
    assert lines[1].startswith("Target 1")
    assert lines[2].startswith("Target 2")
    assert "accuracy=5.00px" in lines[1]


def test_record_passes_the_options_on(tmp_path, monkeypatch, capsys):
    seen = {}

    def fake_run_recording(**kwargs):
        seen.update(kwargs)
        return fake_recording()

    monkeypatch.setattr(record, "run_recording", fake_run_recording)

    main(
        [
            "record", str(tmp_path / "mouse.csv"),
            "--duration-ms", "3000",
            "--settle-ms", "700",
            "--rate-hz", "60",
        ]
    )

    assert seen == {"duration_ms": 3000, "settle_ms": 700, "rate_hz": 60}


def test_record_uses_the_screen_options_for_degrees(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(record, "run_recording", lambda **kwargs: fake_recording())

    main(["record", str(tmp_path / "a.csv")])
    near = capsys.readouterr().out

    main(["record", str(tmp_path / "b.csv"), "--viewing-distance-cm", "120"])
    far = capsys.readouterr().out

    assert near != far


def test_record_rejects_bad_timing_with_a_friendly_error(tmp_path, capsys):
    code = main(
        [
            "record", str(tmp_path / "mouse.csv"),
            "--duration-ms", "100",
            "--settle-ms", "500",
        ]
    )

    assert code == 1
    assert "error:" in capsys.readouterr().err