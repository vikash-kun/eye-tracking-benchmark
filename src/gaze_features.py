"""
Eye features from face landmarks, the input for webcam gaze estimation.

The landmarks come from the MediaPipe face landmarker: 478 points per face,
with x and y as fractions of the image width and height. Points 468 to 477
are the irises. This module only does geometry, so it needs no camera and
no MediaPipe.
"""

import math

import numpy as np


N_LANDMARKS = 478

# the subject's right eye appears on the left side of the image
RIGHT_EYE = {"left_corner": 33, "right_corner": 133, "iris": 468}
LEFT_EYE = {"left_corner": 362, "right_corner": 263, "iris": 473}

NOSE_TIP = 1
OUTER_CORNERS = (33, 263)

FEATURE_NAMES = [
    "right_u", "right_v",
    "left_u", "left_v",
    "head_x", "head_y", "head_scale",
]


def _eye_offset(points, eye):
    """
    Where the iris sits in its eye, as a fraction of the eye width.

    u is the horizontal offset (positive towards the right of the image)
    and v the vertical offset (positive towards the bottom of the image),
    both measured along the line between the eye corners.
    """

    left = points[eye["left_corner"]]
    right = points[eye["right_corner"]]
    iris = points[eye["iris"]]

    axis = right - left
    width = float(np.hypot(axis[0], axis[1]))

    if width == 0:
        raise ValueError("the eye corners are at the same position")

    axis = axis / width
    down = np.array([-axis[1], axis[0]])

    offset = iris - (left + right) / 2

    return float(offset @ axis) / width, float(offset @ down) / width


def eye_features(landmarks, width, height):
    """
    Turn one face's landmarks into a feature vector.

    Args:
        landmarks: array of shape (478, 2) or (478, 3) with x and y as
            fractions of the image size
        width, height: size of the image in pixels (needed so that angles
            in the image are not distorted)

    Returns:
        dict: one value per name in FEATURE_NAMES. right_u, right_v,
        left_u and left_v say where each iris sits in its eye. head_x and
        head_y are the nose position in the image (0 to 1) and head_scale
        is the distance between the outer eye corners as a fraction of the
        image width, which grows as the face comes closer.
    """

    landmarks = np.asarray(landmarks, dtype=float)

    if landmarks.ndim != 2 or landmarks.shape[0] < N_LANDMARKS:
        raise ValueError(
            f"expected {N_LANDMARKS} landmarks including the irises"
        )

    pixels = landmarks[:, :2] * np.array([width, height], dtype=float)

    right_u, right_v = _eye_offset(pixels, RIGHT_EYE)
    left_u, left_v = _eye_offset(pixels, LEFT_EYE)

    corner_a, corner_b = (pixels[index] for index in OUTER_CORNERS)

    return {
        "right_u": right_u,
        "right_v": right_v,
        "left_u": left_u,
        "left_v": left_v,
        "head_x": float(landmarks[NOSE_TIP, 0]),
        "head_y": float(landmarks[NOSE_TIP, 1]),
        "head_scale": math.dist(corner_a, corner_b) / width,
    }