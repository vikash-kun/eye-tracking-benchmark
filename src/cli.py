"""
Command line interface for the benchmark.

Usage: python -m src <command> [options]

Commands:
    run        run the benchmark on simulated gaze data
    simulate   write the example recordings into examples/
    summarize  summarize one gaze recording (CSV file)
    report     compare every recording in a folder and export the tables
    plots      draw the comparison and gaze plots for a folder
    validate   check every device in a folder against pass/fail limits
    study      write one study result file (JSON) for RUXAILAB
    convert    turn a JSON gaze log into a CSV recording
    record     record a session with the mouse pointer as stand-in gaze
    webcam-check  check that the webcam can track the face and irises
    calibrate  calibrate the webcam by looking at dots on the screen
    webcam-record  record the benchmark targets through the webcam
"""

import argparse
import sys
from pathlib import Path

from src.angle import DEFAULT_SETUP, ScreenSetup
from src.thresholds import DEFAULT_THRESHOLDS, Thresholds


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


def make_thresholds(args):
    """Build the pass/fail limits from the command line options."""

    return Thresholds(
        max_accuracy_deg=args.max_accuracy_deg,
        max_precision_deg=args.max_precision_deg,
        max_data_loss=args.max_data_loss
    )


def validate_command(args):
    from src.validate import format_verdicts, run_validation

    verdicts = run_validation(
        args.folder, args.out_dir, make_thresholds(args), make_setup(args)
    )

    print(format_verdicts(verdicts))
    print()
    print(f"Results written to {args.out_dir}")

    # a failed validation is a non-zero exit code, so scripts can react to it
    return 0 if all(verdict["passed"] for verdict in verdicts) else 1


def study_command(args):
    from src.study import run_study

    result = run_study(
        args.folder, args.out_dir, make_thresholds(args), make_setup(args)
    )

    for device in result["devices"]:
        print(f"{device['device']}: {'PASS' if device['passed'] else 'FAIL'}")

    print()
    print(f"All devices passed: {result['all_passed']}")
    print(f"Study result written to {args.out_dir}")

    return 0 if result["all_passed"] else 1


def convert_command(args):
    from src.convert import convert_log_file

    print(f"Wrote {convert_log_file(args.log, args.csv)}")


def record_command(args):
    from src.loader import summarize_csv
    from src.record import record_session
    from src.run_benchmark import format_result

    path = record_session(
        args.csv,
        duration_ms=args.duration_ms,
        settle_ms=args.settle_ms,
        rate_hz=args.rate_hz
    )

    print(f"Wrote {path}")

    for result in summarize_csv(path, make_setup(args)):
        print(format_result(result))


def webcam_check_command(args):
    from src.webcam import check_webcam, format_check

    stats = check_webcam(
        seconds=args.seconds,
        camera_index=args.camera,
        preview=not args.no_preview,
        model_path=args.model
    )

    print(format_check(stats))

    # not finding a face at all means the webcam cannot be used yet
    return 0 if stats["detected"] > 0 else 1


def calibrate_command(args):
    from src.calibrate import calibrate_session, format_calibration

    result, path = calibrate_session(
        args.out,
        camera_index=args.camera,
        model_path=args.model,
        duration_ms=args.duration_ms,
        settle_ms=args.settle_ms
    )

    print(format_calibration(result, make_setup(args)))
    print()
    print(f"Calibration saved to {path}")


def webcam_record_command(args):
    from src.loader import summarize_csv
    from src.run_benchmark import format_result
    from src.webcam_record import record_webcam_session

    path = record_webcam_session(
        args.csv,
        calibration_path=args.calibration,
        camera_index=args.camera,
        model_path=args.model,
        duration_ms=args.duration_ms,
        settle_ms=args.settle_ms,
        rate_hz=args.rate_hz
    )

    print(f"Wrote {path}")

    for result in summarize_csv(path, make_setup(args)):
        print(format_result(result))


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

    # pass/fail limits shared by validate and study
    limits = argparse.ArgumentParser(add_help=False)
    limits.add_argument(
        "--max-accuracy-deg", type=float,
        default=DEFAULT_THRESHOLDS.max_accuracy_deg,
        help="accuracy limit in degrees (default: %(default)s)"
    )
    limits.add_argument(
        "--max-precision-deg", type=float,
        default=DEFAULT_THRESHOLDS.max_precision_deg,
        help="precision limit in degrees (default: %(default)s)"
    )
    limits.add_argument(
        "--max-data-loss", type=float,
        default=DEFAULT_THRESHOLDS.max_data_loss,
        help="data loss limit as a fraction, 0 to 1 (default: %(default)s)"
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

    validate = commands.add_parser(
        "validate", parents=[screen, limits],
        help="check every device in a folder against pass/fail limits"
    )
    validate.add_argument("folder", nargs="?", default=str(EXAMPLES_DIR),
                          help="folder of recordings (default: examples)")
    validate.add_argument("--out-dir", default=str(DATA_DIR),
                          help="where to write the verdicts (default: data)")
    validate.set_defaults(handler=validate_command)

    study = commands.add_parser(
        "study", parents=[screen, limits],
        help="write one study result file (JSON) for RUXAILAB"
    )
    study.add_argument("folder", nargs="?", default=str(EXAMPLES_DIR),
                       help="folder of recordings (default: examples)")
    study.add_argument("--out-dir", default=str(DATA_DIR),
                       help="where to write study_result.json "
                            "(default: data)")
    study.set_defaults(handler=study_command)

    convert = commands.add_parser(
        "convert", help="turn a JSON gaze log into a CSV recording"
    )
    convert.add_argument("log", help="path to the JSON gaze log")
    convert.add_argument("csv", help="where to write the CSV recording")
    convert.set_defaults(handler=convert_command)
    record = commands.add_parser(
        "record", parents=[screen],
        help="record a session with the mouse pointer as stand-in gaze"
    )
    record.add_argument("csv", help="where to save the recording")
    record.add_argument("--duration-ms", type=int, default=2500,
                        help="time each target is shown (default: %(default)s)")
    record.add_argument("--settle-ms", type=int, default=500,
                        help="time skipped at the start of each target "
                             "(default: %(default)s)")
    record.add_argument("--rate-hz", type=int, default=30,
                        help="samples per second (default: %(default)s)")
    record.set_defaults(handler=record_command)

    webcam_check = commands.add_parser(
        "webcam-check",
        help="check that the webcam can track the face and irises"
    )
    webcam_check.add_argument("--seconds", type=float, default=5,
                              help="how long to check (default: %(default)s)")
    webcam_check.add_argument("--camera", type=int, default=0,
                              help="camera number (default: %(default)s)")
    webcam_check.add_argument("--no-preview", action="store_true",
                              help="do not show the camera window")
    webcam_check.add_argument(
        "--model",
        default=str(PROJECT_ROOT / "models" / "face_landmarker.task"),
        help="face landmark model file, downloaded once if missing "
             "(default: %(default)s)"
    )
    webcam_check.set_defaults(handler=webcam_check_command)

    calibrate = commands.add_parser(
        "calibrate", parents=[screen],
        help="calibrate the webcam by looking at dots on the screen"
    )
    calibrate.add_argument("--out", default=str(DATA_DIR / "calibration.json"),
                           help="where to save the calibration "
                                "(default: data/calibration.json)")
    calibrate.add_argument("--camera", type=int, default=0,
                           help="camera number (default: %(default)s)")
    calibrate.add_argument(
        "--model",
        default=str(PROJECT_ROOT / "models" / "face_landmarker.task"),
        help="face landmark model file (default: %(default)s)"
    )
    calibrate.add_argument("--duration-ms", type=int, default=2000,
                           help="time each dot is shown (default: %(default)s)")
    calibrate.add_argument("--settle-ms", type=int, default=700,
                           help="time skipped at the start of each dot "
                                "(default: %(default)s)")
    calibrate.set_defaults(handler=calibrate_command)

    webcam_record = commands.add_parser(
        "webcam-record", parents=[screen],
        help="record the benchmark targets through the webcam"
    )
    webcam_record.add_argument("csv", help="where to save the recording")
    webcam_record.add_argument(
        "--calibration", default=str(DATA_DIR / "calibration.json"),
        help="the calibration to use (default: data/calibration.json)"
    )
    webcam_record.add_argument("--camera", type=int, default=0,
                               help="camera number (default: %(default)s)")
    webcam_record.add_argument(
        "--model",
        default=str(PROJECT_ROOT / "models" / "face_landmarker.task"),
        help="face landmark model file (default: %(default)s)"
    )
    webcam_record.add_argument("--duration-ms", type=int, default=2500,
                               help="time each target is shown "
                                    "(default: %(default)s)")
    webcam_record.add_argument("--settle-ms", type=int, default=700,
                               help="time skipped at the start of each target "
                                    "(default: %(default)s)")
    webcam_record.add_argument("--rate-hz", type=int, default=30,
                               help="samples per second (default: %(default)s)")
    webcam_record.set_defaults(handler=webcam_record_command)
    
    return parser


def main(argv=None):
    """Run a command and return the exit code (0 means success)."""

    args = build_parser().parse_args(argv)

    try:
        # a command returns an exit code, or None for success
        return args.handler(args) or 0
    except (ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())