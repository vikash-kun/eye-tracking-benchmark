import json

from src.cli import main
from src.simulate import DEVICE_PROFILES, simulate_recording


def write_recordings(folder, names=None):
    folder.mkdir(exist_ok=True)

    for name, profile in DEVICE_PROFILES.items():
        if names is None or name in names:
            simulate_recording(**profile).to_csv(
                folder / f"{name}.csv", index=False
            )


def test_validate_fails_when_a_device_fails(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder)

    code = main(["validate", str(folder), "--out-dir", str(tmp_path / "out")])

    output = capsys.readouterr().out

    assert code == 1
    assert "simulated_tracker: PASS" in output
    assert "simulated_webcam: FAIL" in output


def test_validate_passes_when_every_device_passes(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder, names=["simulated_tracker"])

    code = main(["validate", str(folder), "--out-dir", str(tmp_path / "out")])

    assert code == 0
    assert "1 devices checked: 1 passed, 0 failed." in capsys.readouterr().out


def test_looser_limits_let_the_webcam_pass(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder)

    code = main(
        [
            "validate", str(folder),
            "--out-dir", str(tmp_path / "out"),
            "--max-accuracy-deg", "2",
            "--max-precision-deg", "2",
            "--max-data-loss", "0.2",
        ]
    )

    assert code == 0


def test_validate_writes_the_verdicts(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder)
    out_dir = tmp_path / "out"

    main(["validate", str(folder), "--out-dir", str(out_dir)])

    data = json.loads((out_dir / "validation.json").read_text())

    assert data["all_passed"] is False
    assert (out_dir / "validation.csv").exists()


def test_invalid_limit_is_a_friendly_error(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder)

    code = main(["validate", str(folder), "--max-data-loss", "5"])

    assert code == 1
    assert "error:" in capsys.readouterr().err


def test_validate_on_an_empty_folder_is_a_friendly_error(tmp_path, capsys):
    code = main(["validate", str(tmp_path), "--out-dir", str(tmp_path / "out")])

    assert code == 1
    assert "no CSV recordings" in capsys.readouterr().err