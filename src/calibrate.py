"""
Calibrate the webcam: look at dots on the screen so the tool can learn how
your eye features map to screen positions.
"""

import time
from pathlib import Path

from src.angle import DEFAULT_SETUP, pixels_to_degrees
from src.calibration import (
    CALIBRATION_POINTS,
    CalibrationRecorder,
    save_model,
)
from src.record import check_timing
from src.webcam import DEFAULT_MODEL_PATH


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_PATH = PROJECT_ROOT / "data" / "calibration.json"


def run_calibration(read_features, points=CALIBRATION_POINTS,
                    duration_ms=2000, settle_ms=700, rate_hz=30):
    """
    Show the calibration points in a window and collect eye features.

    Args:
        read_features: function returning the eye features of the next
            camera frame, or None if no face was found

    Returns:
        CalibrationRecorder: holding the samples
    """

    check_timing(duration_ms, settle_ms, rate_hz)

    try:
        from src.target import (
            WINDOW_HEIGHT,
            WINDOW_WIDTH,
            create_canvas,
            create_window,
            show_target,
        )
    except ImportError:
        raise OSError("tkinter is not available, so the window cannot be shown")

    recorder = CalibrationRecorder(points, settle_ms)
    interval = max(1, round(1000 / rate_hz))

    window = create_window()
    canvas = create_canvas(window)

    state = {"index": -1, "done": False, "error": None}

    def next_point():
        state["index"] += 1

        if state["index"] >= len(points):
            state["done"] = True
            window.destroy()
            return

        x, y = points[state["index"]]
        show_target(canvas, x, y)
        recorder.start_point(state["index"])
        state["point_start"] = time.monotonic()
        tick()

    def tick():
        since_ms = (time.monotonic() - state["point_start"]) * 1000

        if since_ms >= duration_ms:
            next_point()
            return

        try:
            features = read_features()
        except Exception as error:
            # errors inside a window callback would be lost, so keep it
            state["error"] = error
            window.destroy()
            return

        recorder.add_sample(features, since_ms)
        window.after(interval, tick)

    def start(event):
        canvas.unbind("<Button-1>")
        next_point()

    canvas.bind("<Button-1>", start)

    canvas.create_text(
        WINDOW_WIDTH / 2,
        WINDOW_HEIGHT / 2,
        text=(
            "Keep your head still.\n"
            "Follow each red dot with your eyes only.\n\n"
            "Click to start."
        ),
        font=("Arial", 18),
        fill="black",
        justify="center"
    )

    window.mainloop()

    if state["error"] is not None:
        raise state["error"]

    if not state["done"]:
        raise ValueError("the window was closed before the calibration finished")

    return recorder


def format_calibration(result, setup=DEFAULT_SETUP):
    """Turn the result of a calibration into readable text."""

    def show(pixels):
        return f"{pixels:.0f} px ({pixels_to_degrees(pixels, setup):.1f} deg)"

    return "\n".join(
        [
            f"Points calibrated:     {len(result['kept'])}",
            f"Samples per point:     {min(result['kept'])} to "
            f"{max(result['kept'])}",
            f"Frames with no face:   {sum(result['missed'])}",
            f"Error on the points:   {show(result['train_error_px'])}",
            f"Error at new points:   {show(result['held_out_error_px'])} "
            "(cautious estimate)",
        ]
    )


def calibrate_session(out_path=DEFAULT_OUT_PATH, camera_index=0,
                      model_path=DEFAULT_MODEL_PATH, duration_ms=2000,
                      settle_ms=700):
    """
    Run a full calibration with the webcam and save the model.

    Returns:
        tuple: (result dict from CalibrationRecorder.fit, path of the file)
    """

    from src.tracker import open_tracker

    with open_tracker(camera_index, model_path) as tracker:
        recorder = run_calibration(
            tracker.read_features,
            duration_ms=duration_ms,
            settle_ms=settle_ms,
        )

    result = recorder.fit()

    path = save_model(
        result["model"],
        out_path,
        metadata={
            "points": [list(point) for point in recorder.points],
            "duration_ms": duration_ms,
            "settle_ms": settle_ms,
            "train_error_px": result["train_error_px"],
            "held_out_error_px": result["held_out_error_px"],
        },
    )

    return result, path