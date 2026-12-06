import json

import numpy as np
import pytest

from src.calibration import (
    CALIBRATION_POINTS,
    CalibrationRecorder,
    GazeModel,
    feature_vector,
    fit_gaze_model,
    held_out_error_px,
    load_model,
    mean_error_px,
    save_model,
)


def features_for(position, rng=None, noise=0.0):
    """Eye features of someone looking at a screen position.

    A made-up but sensible rule: the irises move in proportion to where the
    person looks, and the head stays about where it is.
    """

    x, y = position
    jitter = (lambda: rng.normal(0, noise)) if rng is not None else (lambda: 0.0)

    u = (x - 500) / 1000 * 0.4 + jitter()
    v = (y - 350) / 700 * 0.3 + jitter()

    return {
        "right_u": u + jitter() / 10, "right_v": v,
        "left_u": u, "left_v": v + jitter() / 10,
        "head_x": 0.5 + jitter() / 10, "head_y": 0.5, "head_scale": 0.14,
    }


def make_data(points=CALIBRATION_POINTS, per_point=20, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    samples, positions, ids = [], [], []

    for index, point in enumerate(points):
        for _ in range(per_point):
            samples.append(features_for(point, rng, noise))
            positions.append(point)
            ids.append(index)

    return samples, positions, ids


def test_feature_vector_averages_the_eyes():
    features = {
        "right_u": 0.1, "right_v": 0.2, "left_u": 0.3, "left_v": 0.4,
        "head_x": 0.5, "head_y": 0.6, "head_scale": 0.7,
    }

    vector = feature_vector(features)

    assert len(vector) == 8
    assert vector[0] == pytest.approx(0.2)
    assert vector[1] == pytest.approx(0.3)
    assert vector[2] == pytest.approx(0.04)
    assert vector[4] == pytest.approx(0.06)
    assert vector[5:] == [0.5, 0.6, 0.7]


def test_calibration_points_avoid_the_benchmark_targets():
    from src.run_benchmark import TARGETS

    assert len(CALIBRATION_POINTS) == 12
    assert not set(CALIBRATION_POINTS) & set(TARGETS)


def test_model_learns_a_clean_mapping():
    samples, positions, _ = make_data()

    model = fit_gaze_model(samples, positions, ridge=1e-6)

    assert mean_error_px(model, samples, positions) < 1.0


def test_model_predicts_a_point_it_never_saw():
    samples, positions, _ = make_data()
    model = fit_gaze_model(samples, positions, ridge=1e-6)

    x, y = model.predict(features_for((500, 350)))

    assert x == pytest.approx(500, abs=2)
    assert y == pytest.approx(350, abs=2)


def test_model_copes_with_noisy_data():
    samples, positions, _ = make_data(noise=0.01)

    model = fit_gaze_model(samples, positions)

    assert mean_error_px(model, samples, positions) < 60


def test_constant_features_do_not_break_the_fit():
    samples, positions, _ = make_data()
    for sample in samples:
        sample["head_x"] = sample["head_y"] = sample["head_scale"] = 0.3

    model = fit_gaze_model(samples, positions)

    assert mean_error_px(model, samples, positions) < 5


def test_too_few_samples_raise():
    samples, positions, _ = make_data(per_point=1)

    with pytest.raises(ValueError):
        fit_gaze_model(samples[:8], positions[:8])


def test_mismatched_lengths_raise():
    samples, positions, _ = make_data()

    with pytest.raises(ValueError):
        fit_gaze_model(samples, positions[:-1])


def test_held_out_error_is_small_for_a_learnable_mapping():
    samples, positions, ids = make_data(noise=0.002)

    assert held_out_error_px(samples, positions, ids) < 40


def test_held_out_error_needs_several_points():
    samples, positions, ids = make_data(points=CALIBRATION_POINTS[:2])

    with pytest.raises(ValueError):
        held_out_error_px(samples, positions, ids)


def test_model_round_trips_through_a_dict():
    samples, positions, _ = make_data()
    model = fit_gaze_model(samples, positions)

    copy = GazeModel.from_dict(model.to_dict())

    probe = features_for((300, 200))

    assert copy.predict(probe) == pytest.approx(model.predict(probe))


def test_model_round_trips_through_a_file(tmp_path):
    samples, positions, _ = make_data()
    model = fit_gaze_model(samples, positions)

    path = save_model(model, tmp_path / "out" / "calibration.json",
                      metadata={"note": "test"})
    data = json.loads(path.read_text())
    loaded = load_model(path)

    probe = features_for((700, 500))

    assert data["metadata"]["note"] == "test"
    assert loaded.predict(probe) == pytest.approx(model.predict(probe))


def test_unknown_file_version_is_rejected(tmp_path):
    path = tmp_path / "calibration.json"
    path.write_text('{"schema_version": "9.9", "model": {}}')

    with pytest.raises(ValueError, match="version"):
        load_model(path)


def test_recorder_skips_the_settle_time():
    recorder = CalibrationRecorder(CALIBRATION_POINTS, settle_ms=700)
    recorder.start_point(0)

    early = recorder.add_sample(features_for((60, 60)), 300)
    late = recorder.add_sample(features_for((60, 60)), 900)

    assert (early, late) == (False, True)
    assert recorder.kept_per_point()[0] == 1


def test_recorder_counts_missed_frames():
    recorder = CalibrationRecorder(CALIBRATION_POINTS, settle_ms=0)
    recorder.start_point(2)

    recorder.add_sample(None, 100)
    recorder.add_sample(None, 200)
    recorder.add_sample(features_for((700, 60)), 300)

    assert recorder.missed[2] == 2
    assert recorder.kept_per_point()[2] == 1


def test_recorder_needs_a_point_first():
    with pytest.raises(ValueError):
        CalibrationRecorder().add_sample(features_for((60, 60)), 1000)


def fill(recorder, per_point=20, skip=()):
    for index, point in enumerate(recorder.points):
        if index in skip:
            continue
        recorder.start_point(index)
        for step in range(per_point):
            recorder.add_sample(features_for(point), 1000 + step)


def test_recorder_fits_a_model_and_reports_errors():
    recorder = CalibrationRecorder(CALIBRATION_POINTS, settle_ms=0)
    fill(recorder)

    result = recorder.fit(ridge=1e-6)

    assert result["train_error_px"] < 1.0
    assert result["kept"] == [20] * 12
    assert result["missed"] == [0] * 12
    assert result["held_out_error_px"] < 40


def test_recorder_names_the_points_with_too_few_samples():
    recorder = CalibrationRecorder(CALIBRATION_POINTS, settle_ms=0)
    fill(recorder, skip=(3, 7))

    with pytest.raises(ValueError, match="point.*4, 8"):
        recorder.fit()