"""
Record a session with the mouse pointer as stand-in gaze.

A window shows the targets one after the other. While each target is on
screen, the position of the mouse pointer is sampled at a steady rate and
saved in the recording format the benchmark reads. This lets you try the
whole pipeline without an eye tracker. The mouse is not a tracker, so the
results show how steadily the pointer was held on the targets.
"""

import time
from pathlib import Path

import pandas as pd

from src.run_benchmark import TARGETS


COLUMNS = [
    "target_id", "target_x", "target_y",
    "timestamp_ms", "gaze_x", "gaze_y",
]


def check_timing(duration_ms, settle_ms, rate_hz):
    """Check the recording settings (raises ValueError if they make no sense)."""

    if rate_hz <= 0:
        raise ValueError("rate_hz must be positive")

    if settle_ms < 0:
        raise ValueError("settle_ms cannot be negative")

    if duration_ms <= settle_ms:
        raise ValueError("duration_ms must be longer than settle_ms")


class MouseRecorder:
    """
    Collects pointer samples for a list of targets.

    The first settle_ms of every target are skipped, so the movement of the
    pointer towards a new target is not counted as error. A sample with no
    position (the pointer was outside the window) is recorded as lost.
    """

    def __init__(self, targets, settle_ms=500):
        self.targets = list(targets)
        self.settle_ms = settle_ms
        self.rows = []
        self._current = None

    def start_target(self, index):
        """Say which target is on screen now (0 is the first target)."""

        self._current = index

    def add_sample(self, position, timestamp_ms, since_target_ms):
        """
        Record one sample.

        Args:
            position: (x, y) of the pointer, or None when it is outside
            timestamp_ms: time since the recording started
            since_target_ms: time since the current target appeared

        Returns:
            bool: True if the sample was kept, False if it was skipped
        """

        if self._current is None:
            raise ValueError("start_target must be called first")

        if since_target_ms < self.settle_ms:
            return False

        target_x, target_y = self.targets[self._current]
        gaze_x, gaze_y = (None, None) if position is None else position

        self.rows.append(
            {
                "target_id": self._current + 1,
                "target_x": target_x,
                "target_y": target_y,
                "timestamp_ms": round(timestamp_ms),
                "gaze_x": gaze_x,
                "gaze_y": gaze_y,
            }
        )

        return True

    def to_dataframe(self):
        """The samples as a recording table (the format of load_gaze_csv)."""

        if not self.rows:
            raise ValueError("no samples were recorded")

        df = pd.DataFrame(self.rows, columns=COLUMNS)

        # whole numbers with blanks for lost samples
        df[["gaze_x", "gaze_y"]] = df[["gaze_x", "gaze_y"]].astype("Int64")

        return df


def run_recording(targets=TARGETS, duration_ms=2500, settle_ms=500,
                  rate_hz=30):
    """
    Show the targets in a window and record the mouse pointer.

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

    # pointer is the last known position inside the window (None = outside)
    state = {"pointer": None, "index": -1, "done": False}

    def on_move(event):
        state["pointer"] = (event.x, event.y)

    def on_leave(event):
        state["pointer"] = None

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

        recorder.add_sample(
            state["pointer"],
            (now - state["start"]) * 1000,
            since_target_ms
        )
        window.after(interval, tick)

    def start(event):
        canvas.unbind("<Button-1>")
        state["pointer"] = (event.x, event.y)
        state["start"] = time.monotonic()
        next_target()

    canvas.bind("<Motion>", on_move)
    canvas.bind("<Leave>", on_leave)
    canvas.bind("<Button-1>", start)

    canvas.create_text(
        WINDOW_WIDTH / 2,
        WINDOW_HEIGHT / 2,
        text="Click to start.\nThen keep the mouse pointer on each red dot.",
        font=("Arial", 18),
        fill="black",
        justify="center"
    )

    window.mainloop()

    if not state["done"]:
        raise ValueError("the window was closed before the recording finished")

    return recorder.to_dataframe()


def record_session(csv_path, duration_ms=2500, settle_ms=500, rate_hz=30):
    """
    Record a session and save it as a CSV recording.

    Returns:
        Path: where the recording was saved
    """

    recording = run_recording(
        duration_ms=duration_ms, settle_ms=settle_ms, rate_hz=rate_hz
    )

    csv_path = Path(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    recording.to_csv(csv_path, index=False)

    return csv_path