# Eye-Tracking Accuracy Benchmarking and Validation Tool

A Python tool that measures how accurate and precise an eye tracker is. It presents known targets on screen, compares the recorded gaze against them, and reports gaze error, stability and data loss, so webcam-based tracking and external devices can be compared in the same way. The longer-term goal is to run it as a study type or pre-study validation step in RUXAILAB.

## Status

Early development. The full pipeline currently runs on simulated gaze data. Importing real device data, device comparison, plots and the RUXAILAB integration are still to come (see Roadmap).

## What works now

- A target display window that shows known targets one at a time
- Simulated gaze data with noise and lost samples, repeatable with a seed
- Per-target accuracy, precision and data loss
- Conversion of pixel errors to degrees of visual angle
- Export of results to CSV and JSON

## Setup

```
pip install -r requirements.txt
```

## Usage

Run all commands from the project root.

Run the benchmark on simulated data and print one line per target:

```
python -m src.run_benchmark
```

Show the targets in a window (needs a display):

```
python -m src.target
```

Run the tests:

```
python -m pytest

```
## Command line

All features are available from one command, run from the project root:

```
python -m src <command>
```

| Command | What it does |
|---|---|
| `run` | Run the benchmark on simulated gaze data (`--samples`, `--noise`, `--loss-rate`, `--seed`) |
| `simulate` | Write the example recordings into `examples/` |
| `summarize FILE` | Summarize one gaze recording |
| `report [FOLDER]` | Compare every recording in a folder and export the tables (`--out-dir`) |
| `plots [FOLDER]` | Draw the comparison and gaze plots (`--out-dir`) |
| `validate [FOLDER]` | Check each device against pass/fail limits (`--max-accuracy-deg`, `--max-precision-deg`, `--max-data-loss`, `--out-dir`) |
| `study [FOLDER]` | Write one study result file (`study_result.json`) with the verdict for every device (`--out-dir`, plus the validate limits) |
| `convert LOG CSV` | Turn a JSON gaze log into a CSV recording |
| `record CSV` | Record a session with the mouse pointer as stand-in gaze (`--duration-ms`, `--settle-ms`, `--rate-hz`) |

`run`, `summarize`, `report`, `plots`, `validate` and `study` also accept the screen setup used to convert pixels to degrees: `--screen-width-px`, `--screen-width-cm` and `--viewing-distance-cm`. For example:

```
python -m src summarize examples/simulated_webcam.csv --viewing-distance-cm 70
```

Add `--help` to any command to see all of its options.

## Using recorded gaze data

The benchmark can summarize gaze data recorded from a real device. Save the recording as a CSV file with one row per gaze sample and these columns:

| Column | Meaning |
|---|---|
| target_id | Which target was on screen |
| target_x, target_y | Target position on screen, in pixels |
| gaze_x, gaze_y | Gaze position reported by the device, in pixels |
| timestamp_ms | Optional sample time in milliseconds (not used yet) |

If the device did not return a gaze point for a sample, leave gaze_x and gaze_y empty. That sample counts as lost.

Summarize a recording:

```
python -c "from src.loader import summarize_csv; from src.run_benchmark import format_result; [print(format_result(r)) for r in summarize_csv('examples/simulated_webcam.csv')]"
```

The `examples/` folder holds two simulated recordings. They are generated test data, not measurements from real devices.
## Comparing devices

Put one gaze recording per device in a folder, using the CSV format above. The file name becomes the device name. Then run:

```
python -m src.report examples
```

Without a folder name it uses `examples/`. The command prints one row per device:

```
           device  n_targets  n_samples  accuracy_px  accuracy_deg  precision_px  precision_deg data_loss
simulated_tracker          5        300        13.01          0.22         12.74           0.22      0.7%
 simulated_webcam          5        300        68.69          1.18         63.71           1.09     10.3%
```

It also writes `comparison.csv` and `comparison.json` (one row per device) and `per_target.csv` and `per_target.json` (one row per device and target) into the `data/` folder. The JSON files record the screen setup that was used for the degree values.

For each device, accuracy and precision are the mean of its per-target values, so every target counts equally. Data loss is the share of all samples that were lost.

## Plots

Make the plots for a folder of recordings:

```
python -m src.plots examples
```

This saves three images to `data/plots/` (give a second argument to save them somewhere else): a bar chart comparing the devices, and one scatter plot per device showing where the gaze landed around each target.

![Accuracy, precision and data loss per device](docs/device_comparison.png)

![Simulated tracker gaze samples](docs/gaze_simulated_tracker.png)

![Simulated webcam gaze samples](docs/gaze_simulated_webcam.png)

These plots come from the simulated example recordings, not from real devices.

## Validating devices

`validate` checks every device in a folder against pass/fail limits, so it can be used as a pre-study validation step:

```
python -m src validate examples
```

A device passes when its accuracy, precision and data loss are all at or below the limits. The defaults are 1.0 degree for accuracy, 1.0 degree for precision and 10% data loss. They are only a starting point, so set limits that fit your study:

```
python -m src validate examples --max-accuracy-deg 0.5 --max-precision-deg 0.5 --max-data-loss 0.05
```

The command prints a verdict for each device and writes `validation.csv` and `validation.json` to `data/`. The JSON file also records the limits and the screen setup that were used. The exit code is 0 when every device passes and 1 when a device fails (or when there is an error), so scripts can react to the result.

A metric with no value, because every sample was lost, counts as a failure.

## RUXAILAB integration

`study` writes a single JSON file with the verdict for every device and the numbers behind it, and `convert` turns a JSON gaze log from a web study into a recording the benchmark can read:

```
python -m src convert log.json recordings/my_webcam.csv
python -m src study recordings
```

The file formats, and the two ways to use them (a pre-study validation step and a study type), are described in [docs/RUXAILAB.md](docs/RUXAILAB.md).

## Recording with the mouse

You can try the whole pipeline without an eye tracker. `record` shows the targets and uses the mouse pointer as stand-in gaze:

```
python -m src record data/my_mouse.csv
```

A window opens. Click to start, then keep the mouse pointer on each red dot until the next one appears. The first 500 milliseconds of each target are skipped, so the movement towards the dot is not counted, and any time the pointer is outside the window counts as lost data. The recording is saved as a CSV file and summarized right away. It can be used like any other recording, for example in a folder for `report` or `validate`.

Options: `--duration-ms` (time per target, default 2500), `--settle-ms` (time skipped at the start of each target, default 500) and `--rate-hz` (samples per second, default 30). The screen options are used for the summary in degrees.

Pixel positions are measured in the units tkinter uses. If Windows display scaling is above 100%, find the screen width in those units with `python -c "import tkinter; print(tkinter.Tk().winfo_screenwidth())"` and pass it as `--screen-width-px`.

The mouse is a stand-in for a real tracker, so the results show how steady your hand is, not how good a tracker is.

## Metrics

- Accuracy: the mean distance between the valid gaze samples and the target. Lower is better.
- Precision: the combined standard deviation of the x and y positions of the valid gaze samples, which shows how stable the gaze is. Lower is better.
- Data loss: the fraction of samples where the tracker did not return a gaze point.
- Visual angle: accuracy and precision are also given in degrees, using the screen width in pixels, the screen width in centimeters and the viewing distance. The defaults in `src/angle.py` describe a laptop viewed from 60 cm, so replace them with the values of the device under test.

A target where every sample is lost has no accuracy or precision value (they are left empty) rather than a value of 0.

## Project structure

```
src/
  target.py         target display window
  gaze.py           single simulated gaze point
  samples.py        many simulated gaze samples per target
  metrics.py        spatial error and precision
  trial.py          accuracy, precision and data loss per target
  angle.py          pixels to degrees of visual angle
  run_benchmark.py  runs the benchmark across all targets
  export.py         CSV and JSON export
tests/              pytest tests for each module
data/               generated results (CSV and JSON files are not committed)
```

## Roadmap

- Import real gaze data from webcam and external eye trackers
- Compare results across devices and setups
- Plots of gaze error and stability
- Command-line interface
- RUXAILAB integration as a study type or pre-study validation step