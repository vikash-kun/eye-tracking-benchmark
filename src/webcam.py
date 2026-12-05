"""
Webcam access and face tracking, to check that real gaze capture can work.

This is the first step towards benchmarking a webcam: open the camera,
find the face and irises in every frame, and report how reliably that works.
MediaPipe and OpenCV are only imported when needed, so the rest of the tool
works without them (install them with requirements-webcam.txt).
"""

import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

from src.gaze_features import FEATURE_NAMES, eye_features


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "face_landmarker.task"

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/latest/face_landmarker.task"
)

INSTALL_HINT = (
    "MediaPipe is not installed. Install it with: "
    "python -m pip install -r requirements-webcam.txt"
)


def describe_import_error(error):
    """
    Explain why OpenCV or MediaPipe could not be imported.

    A package that is not installed gets the install hint. Anything else,
    for example a file that Windows blocked, gets the real error message.
    """

    if isinstance(error, ModuleNotFoundError) and error.name in (
        "cv2", "mediapipe"
    ):
        return INSTALL_HINT

    return (
        f"OpenCV or MediaPipe is installed but could not be loaded ({error}). "
        "If Windows says that it blocked a file, install the older versions "
        "listed in requirements-webcam.txt"
    )


def ensure_model(path=DEFAULT_MODEL_PATH, downloader=urllib.request.urlretrieve):
    """
    Make sure the face landmark model file exists, downloading it once.

    Returns:
        Path: the model file
    """

    path = Path(path)

    if path.exists() and path.stat().st_size > 0:
        return path

    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")

    try:
        downloader(MODEL_URL, partial)
    except OSError as error:
        partial.unlink(missing_ok=True)
        raise OSError(
            f"could not download the face landmark model ({error}). "
            f"Download it from {MODEL_URL} and save it as {path}"
        )

    partial.replace(path)

    return path


def summarize_check(frames, detected, elapsed_s, feature_rows):
    """
    Summarize a webcam check.

    Returns:
        dict: frames, detected, detection_rate, fps and the mean of every
        feature over the frames where a face was found
    """

    mean_features = {}

    if feature_rows:
        for name in FEATURE_NAMES:
            mean_features[name] = float(
                np.mean([row[name] for row in feature_rows])
            )

    return {
        "frames": frames,
        "detected": detected,
        "detection_rate": detected / frames if frames else 0.0,
        "fps": frames / elapsed_s if elapsed_s > 0 else 0.0,
        "mean_features": mean_features,
    }


def run_check(seconds, read_frame, detect, show=None, clock=time.monotonic):
    """
    Read frames for a number of seconds and see how often a face is found.

    Args:
        seconds: how long to run
        read_frame: function returning the next frame, or None if there
            is no frame
        detect: function (frame, timestamp_ms) returning the landmarks of
            the face as an array, or None when no face was found
        show: optional function (frame, landmarks) called for every frame
            that returns True when the check should stop early
        clock: function returning the time in seconds

    Returns:
        dict: see summarize_check
    """

    start = clock()
    frames = 0
    feature_rows = []

    while clock() - start < seconds:
        frame = read_frame()

        if frame is None:
            break

        frames += 1
        landmarks = detect(frame, round((clock() - start) * 1000))

        if landmarks is not None:
            height, width = frame.shape[:2]
            feature_rows.append(eye_features(landmarks, width, height))

        if show is not None and show(frame, landmarks):
            break

    return summarize_check(
        frames, len(feature_rows), clock() - start, feature_rows
    )


def format_check(stats):
    """Turn the result of a webcam check into readable text."""

    lines = [
        f"Frames read:      {stats['frames']} ({stats['fps']:.1f} per second)",
        f"Face found in:    {stats['detected']} frames "
        f"({stats['detection_rate'] * 100:.0f}%)",
    ]

    if stats["mean_features"]:
        lines.append("Average eye features:")

        for name in FEATURE_NAMES:
            lines.append(f"  {name:<12}{stats['mean_features'][name]:>8.3f}")
    else:
        lines.append(
            "No face was found. Check the lighting, sit in front of the "
            "camera and look at the screen."
        )

    return "\n".join(lines)


def check_webcam(seconds=5, camera_index=0, preview=True,
                 model_path=DEFAULT_MODEL_PATH):
    """
    Open the webcam and check that the face and irises can be tracked.

    Returns:
        dict: see summarize_check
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

    def show(frame, landmarks):
        if landmarks is not None:
            height, width = frame.shape[:2]

            for index in (468, 473):
                x, y = landmarks[index][:2]
                cv2.circle(frame, (int(x * width), int(y * height)), 3,
                           (0, 255, 0), -1)

        cv2.imshow("Webcam check (press q to stop)", frame)

        return cv2.waitKey(1) & 0xFF == ord("q")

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

            return run_check(
                seconds, read_frame, detect, show if preview else None
            )
    finally:
        camera.release()

        if preview:
            cv2.destroyAllWindows()