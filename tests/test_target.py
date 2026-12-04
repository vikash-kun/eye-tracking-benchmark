import csv
import inspect

import pytest

pytest.importorskip("tkinter")

from src.target import save_trial_data


def test_save_trial_data_writes_the_trials(tmp_path):
    trials = [
        {"target_id": 1, "target_x": 500, "target_y": 350,
         "timestamp": "2026-12-04T10:00:00"},
        {"target_id": 2, "target_x": 100, "target_y": 100,
         "timestamp": "2026-12-04T10:00:02"},
    ]

    path = save_trial_data(trials, tmp_path / "out" / "trials.csv")

    with open(path, newline="") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 2
    assert rows[0]["target_id"] == "1"
    assert rows[1]["target_x"] == "100"


def test_default_path_is_in_the_project_data_folder():
    default = inspect.signature(save_trial_data).parameters["path"].default

    # an absolute path, so it does not depend on where the tool is run from
    assert default.is_absolute()
    assert default.parent.name == "data"
    assert default.name == "target_trials.csv"