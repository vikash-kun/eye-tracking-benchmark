"""
A webcam tracker that returns eye features frame by frame.

This is what calibration and webcam recording use. MediaPipe and OpenCV are
only imported when a tracker is opened, so the rest of the tool works
without them.
"""

import sys
import time
from contextlib import contextmanager

import numpy as np

from src.gaze_features import eye_features
from src.webcam import (
    DEFAULT_MODEL_PATH,
    describe_import_error,
    ensure_model,
)


class Tracker:
    """
    Reads frames and turns them into eye features.

    Args:
        read_frame: function returning the next frame, or None if the
            camera gave no frame
        detect: function (frame, timestamp_ms) returning the landmarks of
            the face as an array, or None when no face was found
        clock: function returning the time in seconds
    """

    def __init__(self, read_frame, detect, clock=time.monotonic):
        self._read_frame = read_frame
        self._detect = detect
        self._clock = clock
        self._start = clock()
        self._last_stamp = -1

    def read_features(self):
        """
        Eye features of the next frame, or None if no face was found.

        Raises OSError if the camera stops delivering frames.
        """

        frame = self._read_frame()

        if frame is None:
            raise OSError("the camera stopped delivering frames")

        # the face tracker needs timestamps that always increase
        stamp = max(
            round((self._clock() - self._start) * 1000), self._last_stamp + 1
        )
        self._last_stamp = stamp

        landmarks = self._detect(frame, stamp)

        if landmarks is None:
            return None

        height, width = frame.shape[:2]

        return eye_features(landmarks, width, height)


@contextmanager
def open_tracker(camera_index=0, model_path=DEFAULT_MODEL_PATH):
    """
    Open the webcam and the face tracker.

    Use it in a with statement; the camera is released at the end:

        with open_tracker() as tracker:
            features = tracker.read_features()
    """

    try:
        import cv2
        import mediapipe as mp
    except ImportError as error:
        raise OSError(describe_import_error(error))

    model = ensure_model(model_path)

    camera = cv2.VideoCapture(camera_index)

    if not camera.isOpened() and sys.platform == "win32":
        camera.release()
        camera = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)

    if not camera.isOpened():
        camera.release()
        raise OSError(
            f"could not open camera {camera_index}. Close other programs "
            "that use the camera, or try another number with --camera"
        )

    vision = mp.tasks.vision
    options = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
        running_mode=vision.RunningMode.VIDEO,
        num_faces=1,
    )

    def read_frame():
        ok, frame = camera.read()
        return frame if ok else None

    try:
        with vision.FaceLandmarker.create_from_options(options) as landmarker:
            def detect(frame, timestamp_ms):
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = landmarker.detect_for_video(image, timestamp_ms)

                if not result.face_landmarks:
                    return None

                return np.array(
                    [[p.x, p.y, p.z] for p in result.face_landmarks[0]]
                )

            yield Tracker(read_frame, detect)
    finally:
        camera.release()