"""
Calibration: learn how eye features map to positions on the screen.

The person looks at dots at known screen positions while the webcam
measures the eye features (see gaze_features.py). A ridge regression then
learns to predict the screen position from the features. This module only
does the math and the bookkeeping, so it needs no camera and no window.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


# a 4 x 3 grid over the 1000 x 700 target window. None of these points is
# one of the benchmark targets, so benchmarking afterwards measures how well
# the calibration works at points it was not trained on
CALIBRATION_POINTS = [
    (x, y) for y in (60, 350, 640) for x in (60, 300, 700, 940)
]

SCHEMA_VERSION = "1.0"
FEATURE_COUNT = 8


def feature_vector(features):
    """
    The numbers the model uses, from one dict of eye features.

    The offsets of both eyes are averaged. The squares and the product of
    the averaged offsets let the model bend a little, and the head
    position and size let it allow for the head moving.
    """

    u = (features["right_u"] + features["left_u"]) / 2
    v = (features["right_v"] + features["left_v"]) / 2

    return [
        u, v, u * u, v * v, u * v,
        features["head_x"], features["head_y"], features["head_scale"],
    ]


class GazeModel:
    """Predicts a screen position (in pixels) from eye features."""

    def __init__(self, weights, mean, std):
        self.weights = np.asarray(weights, dtype=float)
        self.mean = np.asarray(mean, dtype=float)
        self.std = np.asarray(std, dtype=float)

    def predict(self, features):
        """Predict (x, y) for one dict of eye features."""

        row = (np.array(feature_vector(features)) - self.mean) / self.std
        x, y = np.append(row, 1.0) @ self.weights

        return float(x), float(y)

    def to_dict(self):
        return {
            "weights": self.weights.tolist(),
            "mean": self.mean.tolist(),
            "std": self.std.tolist(),
        }

    @classmethod
    def from_dict(cls, data):
        return cls(data["weights"], data["mean"], data["std"])


def fit_gaze_model(samples, positions, ridge=1.0):
    """
    Fit a model on eye features measured while looking at known positions.

    Args:
        samples: list of eye feature dicts
        positions: list of (x, y) screen positions, one per sample
        ridge: strength of the regularization (keeps the model stable)

    Returns:
        GazeModel
    """

    if len(samples) != len(positions):
        raise ValueError("samples and positions must have the same length")

    if len(samples) <= FEATURE_COUNT:
        raise ValueError(
            f"need more than {FEATURE_COUNT} samples to fit a model"
        )

    features = np.array([feature_vector(sample) for sample in samples])
    targets = np.asarray(positions, dtype=float)

    mean = features.mean(axis=0)
    std = features.std(axis=0)
    std[std == 0] = 1.0  # a feature that never changes carries no signal

    design = np.hstack([(features - mean) / std, np.ones((len(samples), 1))])

    penalty = ridge * np.eye(design.shape[1])
    penalty[-1, -1] = 0.0  # do not shrink the constant term

    weights = np.linalg.solve(design.T @ design + penalty, design.T @ targets)

    return GazeModel(weights, mean, std)


def mean_error_px(model, samples, positions):
    """Mean distance in pixels between predicted and true positions."""

    errors = [
        np.hypot(px - x, py - y)
        for (px, py), (x, y) in (
            (model.predict(sample), position)
            for sample, position in zip(samples, positions)
        )
    ]

    return float(np.mean(errors))


def held_out_error_px(samples, positions, point_ids, ridge=1.0):
    """
    Error at points the model was not trained on.

    Each calibration point is left out in turn, a model is fitted on the
    other points, and its error at the left-out point is measured. The
    corner points have to be extrapolated, so this is a cautious estimate.
    """

    ids = np.asarray(point_ids)
    unique = sorted(set(point_ids))

    if len(unique) < 3:
        raise ValueError("need at least 3 calibration points")

    errors = []

    for point in unique:
        train = [i for i in range(len(samples)) if ids[i] != point]
        test = [i for i in range(len(samples)) if ids[i] == point]

        model = fit_gaze_model(
            [samples[i] for i in train], [positions[i] for i in train], ridge
        )
        errors.append(
            mean_error_px(
                model,
                [samples[i] for i in test],
                [positions[i] for i in test],
            )
        )

    return float(np.mean(errors))


class CalibrationRecorder:
    """
    Collects eye features while the calibration points are shown.

    The first settle_ms of every point are skipped, because the eyes are
    still moving to the new point. A frame where no face was found is
    counted as missed.
    """

    def __init__(self, points=CALIBRATION_POINTS, settle_ms=700):
        self.points = list(points)
        self.settle_ms = settle_ms
        self.samples = []
        self.positions = []
        self.point_ids = []
        self.missed = [0] * len(self.points)
        self._current = None

    def start_point(self, index):
        """Say which point is on screen now (0 is the first point)."""

        self._current = index

    def add_sample(self, features, since_point_ms):
        """
        Record the eye features of one frame (None if no face was found).

        Returns:
            bool: True if the sample was kept
        """

        if self._current is None:
            raise ValueError("start_point must be called first")

        if since_point_ms < self.settle_ms:
            return False

        if features is None:
            self.missed[self._current] += 1
            return False

        self.samples.append(features)
        self.positions.append(self.points[self._current])
        self.point_ids.append(self._current)

        return True

    def kept_per_point(self):
        """How many samples were kept for each point."""

        return [self.point_ids.count(i) for i in range(len(self.points))]

    def fit(self, ridge=1.0, min_per_point=5):
        """
        Fit the model and measure how good it is.

        Returns:
            dict: model, train_error_px, held_out_error_px, kept, missed
        """

        kept = self.kept_per_point()
        weak = [i + 1 for i, count in enumerate(kept) if count < min_per_point]

        if weak:
            raise ValueError(
                "the face was found in too few frames at point(s) "
                + ", ".join(str(i) for i in weak)
                + ". Sit closer, improve the light and keep still"
            )

        model = fit_gaze_model(self.samples, self.positions, ridge)

        return {
            "model": model,
            "train_error_px": mean_error_px(
                model, self.samples, self.positions
            ),
            "held_out_error_px": held_out_error_px(
                self.samples, self.positions, self.point_ids, ridge
            ),
            "kept": kept,
            "missed": list(self.missed),
        }


def save_model(model, path, metadata=None):
    """Save a model (and notes about how it was made) as a JSON file."""

    payload = {
        "schema_version": SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "metadata": metadata or {},
        "model": model.to_dict(),
    }

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, allow_nan=False)

    return path


def load_model(path):
    """Load a model saved with save_model."""

    with open(path, encoding="utf-8") as f:
        payload = json.load(f)

    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(
            f"unsupported calibration file version: "
            f"{payload.get('schema_version')}"
        )

    return GazeModel.from_dict(payload["model"])