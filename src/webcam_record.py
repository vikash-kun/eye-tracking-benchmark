"""
Record a benchmark session with the webcam.

The targets of the benchmark are shown one after the other. For every camera
frame, the eye features are turned into a screen position with the model from
a calibration (see calibrate.py), and the position is saved in the recording
format the benchmark reads. The recording can then be summarized, compared
with other devices and validated like any other.
"""

import time
from pathlib import Path

from src.calibrate import DEFAULT_OUT_PATH as DEFAULT_CALIBRATION_PATH
from src.calibration import load_model
from src.record import MouseRecorder, check_timing
from src.run_benchmark import TARGETS
from src.webcam import DEFAULT_MODEL_PATH


def load_calibration(path):
    """Load a calibration, with a clear message if there is none yet."""

    path = Path(path)

    if not path.exists():
        raise OSError(
            f"no calibration found at {path}. "
            "Run this first: python -m src calibrate"
        )

    return load_model(path)


def make_position_reader(read_features, model):
    """
    Turn a reader of eye features into a reader of screen positions.

    The position is (x, y) in whole pixels, or None when no face was found.
    """

    def read_position():
        features = read_features()

        if features is None:
            return None

        x, y = model.predict(features)

        return round(x), round(y)

    return read_position


def run_targets(read_position, targets=TARGETS, duration_ms=2500,
                settle_ms=700, rate_hz=30):
    """
    Show the targets in a window and record the position that is read.

    Args:
        read_position: function returning the current gaze position as
            (x, y), or None when there is none

    Returns:
        DataFrame: the recording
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

    recorder = MouseRecorder(targets, settle_ms)
    interval = max(1, round(1000 / rate_hz))

    window = create_window()
    canvas = create_canvas(window)

    state = {"index": -1, "done": False, "error": None}

    def next_target():
        state["index"] += 1

        if state["index"] >= len(targets):
            state["done"] = True
            window.destroy()
            return

        x, y = targets[state["index"]]
        show_target(canvas, x, y)
        recorder.start_target(state["index"])
        state["target_start"] = time.monotonic()
        tick()

    def tick():
        now = time.monotonic()
        since_target_ms = (now - state["target_start"]) * 1000

        if since_target_ms >= duration_ms:
            next_target()
            return

        try:
            position = read_position()
        except Exception as error:
            # errors inside a window callback would be lost, so keep it
            state["error"] = error
            window.destroy()
            return

        recorder.add_sample(
            position,
            (now - state["start"]) * 1000,
            since_target_ms
        )
        window.after(interval, tick)

    def start(event):
        canvas.unbind("<Button-1>")
        state["start"] = time.monotonic()
        next_target()

    canvas.bind("<Button-1>", start)

    canvas.create_text(
        WINDOW_WIDTH / 2,
        WINDOW_HEIGHT / 2,
        text=(
            "Look at each red dot until the next one appears.\n"
            "Keep your head still, as in the calibration.\n\n"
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
        raise ValueError("the window was closed before the recording finished")

    return recorder.to_dataframe()


def record_webcam_session(csv_path, calibration_path=DEFAULT_CALIBRATION_PATH,
                          camera_index=0, model_path=DEFAULT_MODEL_PATH,
                          duration_ms=2500, settle_ms=700, rate_hz=30):
    """
    Record the benchmark targets through the webcam and save a CSV recording.

    Returns:
        Path: where the recording was saved
    """

    check_timing(duration_ms, settle_ms, rate_hz)

    model = load_calibration(calibration_path)

    from src.tracker import open_tracker

    with open_tracker(camera_index, model_path) as tracker:
        recording = run_targets(
            make_position_reader(tracker.read_features, model),
            duration_ms=duration_ms,
            settle_ms=settle_ms,
            rate_hz=rate_hz,
        )

    csv_path = Path(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    recording.to_csv(csv_path, index=False)

    return csv_path