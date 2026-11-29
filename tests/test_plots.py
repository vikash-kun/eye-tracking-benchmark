import matplotlib.pyplot as plt

from src.compare import compare_devices
from src.plots import (
    main,
    make_plots,
    plot_device_comparison,
    plot_gaze_scatter,
)
from src.simulate import DEVICE_PROFILES, simulate_recording

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def make_comparison():
    result = {
        "accuracy_px": 10, "accuracy_deg": 0.2,
        "precision_px": 4, "precision_deg": 0.08,
        "n_samples": 10, "n_valid": 9,
    }

    return compare_devices({"a": [result], "b": [result]})


def write_recordings(folder):
    for name, profile in DEVICE_PROFILES.items():
        simulate_recording(**profile).to_csv(folder / f"{name}.csv", index=False)


def is_png(path):
    return path.read_bytes().startswith(PNG_SIGNATURE)


def test_device_comparison_plot_is_a_png(tmp_path):
    path = plot_device_comparison(make_comparison(), tmp_path / "plot.png")

    assert path.exists()
    assert is_png(path)


def test_plot_creates_missing_folders(tmp_path):
    path = plot_device_comparison(
        make_comparison(), tmp_path / "nested" / "dir" / "plot.png"
    )

    assert path.exists()


def test_comparison_plot_handles_a_device_with_no_values(tmp_path):
    failed = {
        "accuracy_px": None, "accuracy_deg": None,
        "precision_px": None, "precision_deg": None,
        "n_samples": 10, "n_valid": 0,
    }
    comparison = compare_devices({"failed": [failed]})

    path = plot_device_comparison(comparison, tmp_path / "plot.png")

    assert is_png(path)


def test_gaze_scatter_is_a_png(tmp_path):
    recording = simulate_recording(noise=10, loss_rate=0.1, seed=1)

    path = plot_gaze_scatter(recording, tmp_path / "gaze.png")

    assert is_png(path)


def test_gaze_scatter_handles_a_fully_lost_target(tmp_path):
    recording = simulate_recording(noise=10, loss_rate=1.0, n_samples=5, seed=1)

    path = plot_gaze_scatter(recording, tmp_path / "gaze.png")

    assert is_png(path)


def test_plots_do_not_leave_figures_open(tmp_path):
    plot_device_comparison(make_comparison(), tmp_path / "a.png")
    plot_gaze_scatter(
        simulate_recording(noise=10, loss_rate=0.0, seed=1), tmp_path / "b.png"
    )

    assert plt.get_fignums() == []


def test_make_plots_writes_one_image_per_recording(tmp_path):
    recordings = tmp_path / "recordings"
    recordings.mkdir()
    write_recordings(recordings)

    written = make_plots(recordings, tmp_path / "plots")

    assert sorted(path.name for path in written) == [
        "device_comparison.png",
        "gaze_simulated_tracker.png",
        "gaze_simulated_webcam.png",
    ]
    assert all(is_png(path) for path in written)


def test_main_reports_the_files_it_wrote(tmp_path, capsys):
    recordings = tmp_path / "recordings"
    recordings.mkdir()
    write_recordings(recordings)

    main([str(recordings), str(tmp_path / "plots")])

    output = capsys.readouterr().out

    assert "device_comparison.png" in output
    assert "gaze_simulated_webcam.png" in output