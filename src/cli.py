"""
Command line interface for the benchmark.

Usage: python -m src <command> [options]

Commands:
    run        run the benchmark on simulated gaze data
    simulate   write the example recordings into examples/
    summarize  summarize one gaze recording (CSV file)
    report     compare every recording in a folder and export the tables
    plots      draw the comparison and gaze plots for a folder
"""

import argparse
import sys
from pathlib import Path

from src.angle import DEFAULT_SETUP, ScreenSetup


PROJECT_ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = PROJECT_ROOT / "examples"
DATA_DIR = PROJECT_ROOT / "data"


def make_setup(args):
    """Build the screen setup from the command line options."""

    return ScreenSetup(
        width_px=args.screen_width_px,
        width_cm=args.screen_width_cm,
        viewing_distance_cm=args.viewing_distance_cm
    )


def run_command(args):
    from src.run_benchmark import format_result, run_benchmark

    results = run_benchmark(
        n_samples=args.samples,
        noise=args.noise,
        loss_rate=args.loss_rate,
        seed=args.seed,
        setup=make_setup(args)
    )

    for result in results:
        print(format_result(result))


def simulate_command(args):
    from src.simulate import write_examples

    for path in write_examples():
        print(f"Wrote {path}")


def summarize_command(args):
    from src.loader import summarize_csv
    from src.run_benchmark import format_result

    for result in summarize_csv(args.csv, make_setup(args)):
        print(format_result(result))


def report_command(args):
    from src.compare import best_device
    from src.report import format_comparison, run_report

    comparison = run_report(args.folder, args.out_dir, make_setup(args))

    print(format_comparison(comparison))
    print()
    print(f"Best accuracy: {best_device(comparison)}")
    print(f"Results written to {args.out_dir}")


def plots_command(args):
    # imported here so the other commands work even without matplotlib
    from src.plots import make_plots

    for path in make_plots(args.folder, args.out_dir, make_setup(args)):
        print(f"Wrote {path}")


def build_parser():
    """Build the argument parser with all commands."""

    parser = argparse.ArgumentParser(
        prog="python -m src",
        description="Eye-tracking accuracy benchmarking tool."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    # options shared by every command that converts pixels to degrees
    screen = argparse.ArgumentParser(add_help=False)
    screen.add_argument(
        "--screen-width-px", type=int, default=DEFAULT_SETUP.width_px,
        help="screen width in pixels (default: %(default)s)"
    )
    screen.add_argument(
        "--screen-width-cm", type=float, default=DEFAULT_SETUP.width_cm,
        help="screen width in centimeters (default: %(default)s)"
    )
    screen.add_argument(
        "--viewing-distance-cm", type=float,
        default=DEFAULT_SETUP.viewing_distance_cm,
        help="distance from the eyes to the screen in centimeters "
             "(default: %(default)s)"
    )

    run = commands.add_parser(
        "run", parents=[screen],
        help="run the benchmark on simulated gaze data"
    )
    run.add_argument("--samples", type=int, default=60,
                     help="gaze samples per target (default: %(default)s)")
    run.add_argument("--noise", type=int, default=10,
                     help="random error in pixels (default: %(default)s)")
    run.add_argument("--loss-rate", type=float, default=0.05,
                     help="share of lost samples, 0 to 1 "
                          "(default: %(default)s)")
    run.add_argument("--seed", type=int, default=None,
                     help="make the run repeatable")
    run.set_defaults(handler=run_command)

    simulate = commands.add_parser(
        "simulate", help="write the example recordings into examples/"
    )
    simulate.set_defaults(handler=simulate_command)

    summarize = commands.add_parser(
        "summarize", parents=[screen],
        help="summarize one gaze recording (CSV file)"
    )
    summarize.add_argument("csv", help="path to the recording")
    summarize.set_defaults(handler=summarize_command)

    report = commands.add_parser(
        "report", parents=[screen],
        help="compare every recording in a folder and export the tables"
    )
    report.add_argument("folder", nargs="?", default=str(EXAMPLES_DIR),
                        help="folder of recordings (default: examples)")
    report.add_argument("--out-dir", default=str(DATA_DIR),
                        help="where to write the tables (default: data)")
    report.set_defaults(handler=report_command)

    plots = commands.add_parser(
        "plots", parents=[screen],
        help="draw the comparison and gaze plots for a folder"
    )
    plots.add_argument("folder", nargs="?", default=str(EXAMPLES_DIR),
                       help="folder of recordings (default: examples)")
    plots.add_argument("--out-dir", default=str(DATA_DIR / "plots"),
                       help="where to save the images (default: data/plots)")
    plots.set_defaults(handler=plots_command)

    return parser


def main(argv=None):
    """Run a command and return the exit code (0 means success)."""

    args = build_parser().parse_args(argv)

    try:
        args.handler(args)
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())