import subprocess
import sys
from pathlib import Path

import pytest

from src.cli import main
from src.simulate import DEVICE_PROFILES, simulate_recording

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def write_recordings(folder):
    folder.mkdir(exist_ok=True)

    for name, profile in DEVICE_PROFILES.items():
        simulate_recording(**profile).to_csv(folder / f"{name}.csv", index=False)


def test_run_prints_one_line_per_target(capsys):
    assert main(["run", "--seed", "1"]) == 0

    lines = capsys.readouterr().out.strip().splitlines()

    assert len(lines) == 5
    assert lines[0].startswith("Target 1")


def test_run_with_the_same_seed_repeats(capsys):
    main(["run", "--seed", "3"])
    first = capsys.readouterr().out

    main(["run", "--seed", "3"])
    second = capsys.readouterr().out

    assert first == second


def test_run_options_change_the_result(capsys):
    main(["run", "--seed", "3", "--noise", "5"])
    low_noise = capsys.readouterr().out

    main(["run", "--seed", "3", "--noise", "50"])
    high_noise = capsys.readouterr().out

    assert low_noise != high_noise


def test_screen_options_change_the_degrees(capsys):
    main(["run", "--seed", "3"])
    near = capsys.readouterr().out

    main(["run", "--seed", "3", "--viewing-distance-cm", "120"])
    far = capsys.readouterr().out

    assert near != far


def test_invalid_screen_setup_is_a_friendly_error(capsys):
    code = main(["run", "--screen-width-px", "0"])

    captured = capsys.readouterr()

    assert code == 1
    assert "error:" in captured.err


def test_run_rejects_a_bad_loss_rate(capsys):
    assert main(["run", "--loss-rate", "2"]) == 1
    assert "error:" in capsys.readouterr().err


def test_summarize_prints_one_line_per_target(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder)

    code = main(["summarize", str(folder / "simulated_webcam.csv")])

    lines = capsys.readouterr().out.strip().splitlines()

    assert code == 0
    assert len(lines) == 5


def test_summarize_a_missing_file_is_a_friendly_error(tmp_path, capsys):
    code = main(["summarize", str(tmp_path / "missing.csv")])

    assert code == 1
    assert "error:" in capsys.readouterr().err


def test_report_writes_the_tables(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder)
    out_dir = tmp_path / "out"

    code = main(["report", str(folder), "--out-dir", str(out_dir)])

    output = capsys.readouterr().out

    assert code == 0
    assert "Best accuracy: simulated_tracker" in output
    assert (out_dir / "comparison.csv").exists()
    assert (out_dir / "per_target.json").exists()


def test_report_on_an_empty_folder_is_a_friendly_error(tmp_path, capsys):
    code = main(["report", str(tmp_path), "--out-dir", str(tmp_path / "out")])

    assert code == 1
    assert "no CSV recordings" in capsys.readouterr().err


def test_plots_writes_the_images(tmp_path, capsys):
    folder = tmp_path / "recordings"
    write_recordings(folder)
    out_dir = tmp_path / "plots"

    code = main(["plots", str(folder), "--out-dir", str(out_dir)])

    assert code == 0
    assert (out_dir / "device_comparison.png").exists()
    assert (out_dir / "gaze_simulated_webcam.png").exists()


def test_simulate_writes_the_example_recordings(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("src.simulate.EXAMPLES_DIR", tmp_path / "examples")

    code = main(["simulate"])

    assert code == 0
    assert (tmp_path / "examples" / "simulated_tracker.csv").exists()
    assert (tmp_path / "examples" / "simulated_webcam.csv").exists()


def test_a_command_is_required(capsys):
    with pytest.raises(SystemExit) as error:
        main([])

    assert error.value.code == 2


def test_help_lists_the_commands(capsys):
    with pytest.raises(SystemExit) as error:
        main(["--help"])

    output = capsys.readouterr().out

    assert error.value.code == 0
    for command in ("run", "simulate", "summarize", "report", "plots"):
        assert command in output


def test_python_dash_m_src_works():
    result = subprocess.run(
        [sys.executable, "-m", "src", "run", "--seed", "1"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert "Target 1" in result.stdout