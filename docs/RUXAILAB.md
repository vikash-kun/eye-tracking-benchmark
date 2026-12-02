# Using the benchmark with RUXAILAB

The benchmark can fit into RUXAILAB in two ways:

- As a pre-study validation step: before a study starts, the participant's device is tested with the targets, and the study continues only if the device passes.
- As a study type: the targets are run as a study, and the per-device and per-target results are shown.

The two file formats below are proposed by this tool. They have not been agreed with the RUXAILAB maintainers yet, so review them with the maintainers before building an integration on top of them.

## The flow

1. The web app shows the targets and saves the gaze samples as a gaze log (JSON).
2. `python -m src convert LOG.json DEVICE.csv` turns a gaze log into a recording. The file name becomes the device name, so put the recordings of all devices into one folder.
3. `python -m src study FOLDER` benchmarks every recording in the folder and writes `study_result.json`.
4. The web app reads `study_result.json`. The `all_passed` field is the validation gate.

## Gaze log (input)

```json
{
  "samples": [
    {"t": 0,  "target_id": 1, "target_x": 500, "target_y": 350, "x": 512.3, "y": 340.1},
    {"t": 33, "target_id": 1, "target_x": 500, "target_y": 350, "x": null, "y": null}
  ]
}
```

- `target_id`, `target_x` and `target_y` describe the target that was on screen for that sample. Positions are in screen pixels.
- `x` and `y` are the gaze position in screen pixels. Use `null` when the tracker returned no gaze point. That sample counts as lost.
- `t` is the sample time in milliseconds. It is optional.
- A plain list of samples, without the `samples` wrapper, also works.

## Study result (output)

The example is shortened and its values are only examples. A real file has all three checks and every target for each device.

```json
{
  "schema_version": "1.0",
  "generated_at": "2026-12-02T11:03:54+00:00",
  "source": "recordings",
  "screen_setup": {"width_px": 1920, "width_cm": 34.5, "viewing_distance_cm": 60.0},
  "thresholds": {"max_accuracy_deg": 1.0, "max_precision_deg": 1.0, "max_data_loss": 0.1},
  "all_passed": false,
  "devices": [
    {
      "device": "my_webcam",
      "passed": false,
      "summary": {
        "n_targets": 5, "n_samples": 300,
        "accuracy_px": 68.7, "accuracy_deg": 1.18,
        "precision_px": 63.7, "precision_deg": 1.09,
        "data_loss": 0.103
      },
      "checks": [
        {"metric": "accuracy_deg", "value": 1.18, "limit": 1.0, "passed": false}
      ],
      "targets": [
        {
          "target_id": 1, "target_x": 500, "target_y": 350,
          "n_samples": 60, "n_valid": 54,
          "accuracy_px": 70.1, "accuracy_deg": 1.2,
          "precision_px": 65.0, "precision_deg": 1.1,
          "data_loss": 0.1
        }
      ]
    }
  ]
}
```

- `all_passed` is true only when every device passed. Use it as the validation gate.
- `checks` lists each metric of a device with its value, its limit and whether it passed. A metric with no value, because every sample was lost, is `null` and counts as a failure.
- `summary` holds the overall numbers for the device. Accuracy and precision are the mean of the per-target values. `data_loss` is the share of all samples that were lost.
- `thresholds` and `screen_setup` record the settings the result was made with.
- `schema_version` changes when the format changes in a way that breaks readers.

## Exit codes

`python -m src study` exits with 0 when every device passed, and with 1 when a device failed or an error happened. An error also prints a message that starts with `error:`.