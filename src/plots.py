"""Plots for comparing devices and for seeing where the gaze lands."""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw straight to image files, no window needed

import matplotlib.pyplot as plt

from src.angle import DEFAULT_SETUP
from src.compare import compare_devices, devices_from_folder
from src.loader import load_gaze_csv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = PROJECT_ROOT / "examples"
DEFAULT_OUT_DIR = PROJECT_ROOT / "data" / "plots"


def _save_figure(fig, path):
    """Save a figure as an image, creating folders as needed."""

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fig.savefig(path, dpi=150)
    plt.close(fig)

    return path


def plot_device_comparison(comparison, path):
    """
    Bar charts of accuracy, precision and data loss for each device.

    Args:
        comparison: the table from compare_devices
        path: where to save the PNG image
    """

    devices = list(comparison["device"])
    positions = list(range(len(devices)))
    width = 0.38

    # a device where every sample was lost has None here; show it as a gap
    accuracy = comparison["accuracy_deg"].astype(float)
    precision = comparison["precision_deg"].astype(float)

    fig, (ax_error, ax_loss) = plt.subplots(1, 2, figsize=(10, 4.5))

    ax_error.bar(
        [p - width / 2 for p in positions],
        accuracy,
        width,
        label="Accuracy"
    )
    ax_error.bar(
        [p + width / 2 for p in positions],
        precision,
        width,
        label="Precision"
    )
    ax_error.set_xticks(positions)
    ax_error.set_xticklabels(devices, rotation=15, ha="right")
    ax_error.set_ylabel("Visual angle (degrees)")
    ax_error.set_title("Accuracy and precision (lower is better)")
    ax_error.legend()

    ax_loss.bar(positions, comparison["data_loss"] * 100, color="tab:gray")
    ax_loss.set_xticks(positions)
    ax_loss.set_xticklabels(devices, rotation=15, ha="right")
    ax_loss.set_ylabel("Data loss (%)")
    ax_loss.set_title("Data loss (lower is better)")

    fig.tight_layout()

    return _save_figure(fig, path)


def plot_gaze_scatter(
    recording,
    path,
    title="Gaze samples around each target"
):
    """
    Scatter plot of where the gaze landed, with the targets marked.

    Args:
        recording: a gaze recording table (see load_gaze_csv)
        path: where to save the PNG image
    """

    fig, ax = plt.subplots(figsize=(8, 5.6))

    for index, (_, group) in enumerate(
        recording.groupby("target_id", sort=False)
    ):
        valid = group.dropna(subset=["gaze_x", "gaze_y"])

        ax.scatter(
            valid["gaze_x"].astype(float),
            valid["gaze_y"].astype(float),
            s=10,
            alpha=0.5,
            color=f"C{index % 10}"
        )
        ax.scatter(
            group["target_x"].iloc[0],
            group["target_y"].iloc[0],
            marker="x",
            s=120,
            linewidths=2,
            color="black",
            zorder=3
        )

    ax.scatter([], [], marker="x", color="black", label="Target")
    ax.legend(loc="upper center")

    ax.invert_yaxis()  # screen coordinates: y grows downwards
    ax.set_aspect("equal")
    ax.set_xlabel("x (pixels)")
    ax.set_ylabel("y (pixels)")
    ax.set_title(title)

    fig.tight_layout()

    return _save_figure(fig, path)


def make_plots(folder=EXAMPLES_DIR, out_dir=DEFAULT_OUT_DIR,
               setup=DEFAULT_SETUP):
    """
    Make every plot for a folder of recordings.

    Saves device_comparison.png and one gaze_<device>.png per recording.

    Returns:
        list: the paths of the images written
    """

    out_dir = Path(out_dir)

    comparison = compare_devices(devices_from_folder(folder, setup))

    written = [
        plot_device_comparison(comparison, out_dir / "device_comparison.png")
    ]

    for csv_path in sorted(Path(folder).glob("*.csv")):
        written.append(
            plot_gaze_scatter(
                load_gaze_csv(csv_path),
                out_dir / f"gaze_{csv_path.stem}.png",
                title=f"{csv_path.stem}: gaze samples around each target"
            )
        )

    return written


def main(argv=None):
    """Command line entry point: python -m src.plots [folder] [out_dir]"""

    args = sys.argv[1:] if argv is None else argv

    folder = args[0] if len(args) > 0 else EXAMPLES_DIR
    out_dir = args[1] if len(args) > 1 else DEFAULT_OUT_DIR

    for path in make_plots(folder, out_dir):
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()