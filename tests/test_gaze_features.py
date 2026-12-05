import numpy as np
import pytest

from src.gaze_features import FEATURE_NAMES, N_LANDMARKS, eye_features

WIDTH, HEIGHT = 640, 480

# pixel positions of a simple face: two eyes 40 px wide, nose in the middle
FACE = {
    33: (200, 200), 133: (240, 200), 468: (220, 200),    # right eye
    362: (400, 200), 263: (440, 200), 473: (420, 200),   # left eye
    1: (320, 260),                                       # nose tip
}


def make_landmarks(points, width=WIDTH, height=HEIGHT):
    """Build a landmark array (fractions of the image) from pixel points."""

    landmarks = np.zeros((N_LANDMARKS, 3))

    for index, (x, y) in points.items():
        landmarks[index] = (x / width, y / height, 0)

    return landmarks


def moved(**changes):
    """The simple face with some landmarks moved."""

    points = dict(FACE)
    points.update({int(key[1:]): value for key, value in changes.items()})

    return points


def test_centered_irises_give_zero_offsets():
    features = eye_features(make_landmarks(FACE), WIDTH, HEIGHT)

    for name in ("right_u", "right_v", "left_u", "left_v"):
        assert features[name] == pytest.approx(0.0)


def test_iris_moving_right_gives_a_positive_u():
    # 10 px to the right in an eye that is 40 px wide
    face = moved(i468=(230, 200), i473=(430, 200))

    features = eye_features(make_landmarks(face), WIDTH, HEIGHT)

    assert features["right_u"] == pytest.approx(0.25)
    assert features["left_u"] == pytest.approx(0.25)
    assert features["right_v"] == pytest.approx(0.0)


def test_iris_moving_down_gives_a_positive_v():
    face = moved(i468=(220, 208), i473=(420, 208))

    features = eye_features(make_landmarks(face), WIDTH, HEIGHT)

    assert features["right_v"] == pytest.approx(0.2)
    assert features["left_v"] == pytest.approx(0.2)
    assert features["right_u"] == pytest.approx(0.0)


def test_offsets_are_measured_along_a_tilted_eye():
    # right eye tilted: the corners are 40 px apart and 20 px higher/lower
    face = moved(i33=(200, 200), i133=(240, 220))
    # the iris sits a quarter of the way past the middle, along the eye line
    face[468] = (220 + 0.25 * 40, 210 + 0.25 * 20)

    features = eye_features(make_landmarks(face), WIDTH, HEIGHT)

    assert features["right_u"] == pytest.approx(0.25)
    assert features["right_v"] == pytest.approx(0.0, abs=1e-9)


def test_features_do_not_depend_on_the_image_size():
    face = moved(i468=(230, 204), i473=(430, 204))

    small = eye_features(make_landmarks(face), WIDTH, HEIGHT)
    large = eye_features(
        make_landmarks(face, width=1280, height=960), 1280, 960
    )

    for name in ("right_u", "right_v", "left_u", "left_v"):
        assert small[name] == pytest.approx(large[name])


def test_head_position_and_scale():
    features = eye_features(make_landmarks(FACE), WIDTH, HEIGHT)

    assert features["head_x"] == pytest.approx(0.5)
    assert features["head_y"] == pytest.approx(260 / 480)
    # the outer eye corners are at x = 200 and x = 440
    assert features["head_scale"] == pytest.approx(240 / 640)


def test_face_closer_to_the_camera_has_a_larger_scale():
    near = {index: (x * 1.2, y) for index, (x, y) in FACE.items()}

    far_scale = eye_features(make_landmarks(FACE), WIDTH, HEIGHT)["head_scale"]
    near_scale = eye_features(make_landmarks(near), WIDTH, HEIGHT)["head_scale"]

    assert near_scale > far_scale


def test_features_have_every_name():
    features = eye_features(make_landmarks(FACE), WIDTH, HEIGHT)

    assert list(features) == FEATURE_NAMES


def test_two_dimensional_landmarks_work():
    landmarks = make_landmarks(FACE)[:, :2]

    assert eye_features(landmarks, WIDTH, HEIGHT)["right_u"] == pytest.approx(0)


def test_too_few_landmarks_raise():
    with pytest.raises(ValueError):
        eye_features(np.zeros((468, 3)), WIDTH, HEIGHT)


def test_eye_with_both_corners_in_one_place_raises():
    face = moved(i133=(200, 200))

    with pytest.raises(ValueError):
        eye_features(make_landmarks(face), WIDTH, HEIGHT)