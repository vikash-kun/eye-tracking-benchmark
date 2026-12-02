import json

from src.cli import main
from src.simulate import DEVICE_PROFILES, simulate_recording
from src.study import check_study_result

LOG = {
    "samples": [
        {"t": 0, "target_id": 1, "target_x": 100, "target_y": 100,
         "x": 103, "y": 104},
        {"t": 33, "target_id": 1, "target_x": 100, "target_y": 100,
         "x": 100, "y": 100},
    ]
}


def write_recordings(folder, names=None):
    folder.mkdir(exist_ok=True)

    for name, profile in DEVICE_PROFILES.items():
        if names is None or name in names:
            simulate_recording(**profile).to_csv(
                folder / f"{name}.csv", index=False
            )


def test_study_writes_a_valid_result(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder)
    out_dir = tmp_path / "out"

    code = main(["study", str(folder), "--out-dir", str(out_dir)])

    output = capsys.readouterr().out
    data = json.loads((out_dir / "study_result.json").read_text())

    assert code == 1
    assert "simulated_tracker: PASS" in output
    assert "simulated_webcam: FAIL" in output
    assert "All devices passed: False" in output
    assert check_study_result(data) == []


def test_study_succeeds_when_every_device_passes(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder, names=["simulated_tracker"])

    code = main(["study", str(folder), "--out-dir", str(tmp_path / "out")])

    assert code == 0
    assert "All devices passed: True" in capsys.readouterr().out


def test_study_accepts_custom_limits(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder)

    code = main(
        [
            "study", str(folder),
            "--out-dir", str(tmp_path / "out"),
            "--max-accuracy-deg", "2",
            "--max-precision-deg", "2",
            "--max-data-loss", "0.2",
        ]
    )

    assert code == 0


def test_study_on_an_empty_folder_is_a_friendly_error(tmp_path, capsys):
    code = main(["study", str(tmp_path), "--out-dir", str(tmp_path / "out")])

    assert code == 1
    assert "no CSV recordings" in capsys.readouterr().err


def test_convert_writes_a_csv_recording(tmp_path, capsys):
    log_path = tmp_path / "log.json"
    log_path.write_text(json.dumps(LOG), encoding="utf-8")
    csv_path = tmp_path / "webcam.csv"

    code = main(["convert", str(log_path), str(csv_path)])

    assert code == 0
    assert csv_path.exists()
    assert "Wrote" in capsys.readouterr().out


def test_convert_then_summarize(tmp_path, capsys):
    log_path = tmp_path / "log.json"
    log_path.write_text(json.dumps(LOG), encoding="utf-8")
    csv_path = tmp_path / "webcam.csv"

    main(["convert", str(log_path), str(csv_path)])
    capsys.readouterr()

    code = main(["summarize", str(csv_path)])

    assert code == 0
    assert "Target 1" in capsys.readouterr().out


def test_convert_a_missing_log_is_a_friendly_error(tmp_path, capsys):
    code = main(["convert", str(tmp_path / "nope.json"), str(tmp_path / "x.csv")])

    assert code == 1
    assert "error:" in capsys.readouterr().err


def test_convert_a_log_without_samples_is_a_friendly_error(tmp_path, capsys):
    log_path = tmp_path / "log.json"
    log_path.write_text('{"samples": []}', encoding="utf-8")

    code = main(["convert", str(log_path), str(tmp_path / "x.csv")])

    assert code == 1
    assert "error:" in capsys.readouterr().err