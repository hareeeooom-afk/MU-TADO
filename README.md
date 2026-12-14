# MU-TADO · UAV task offloading for IoT networks

[System guide (PDF)](docs/system-guide.pdf) · [Upgrade guide (PDF)](docs/upgrade-guide.pdf)

How quickly can a fleet of moving drones clear a queue of sensor requests while managing limited battery power? This Python capstone simulates task assignment, data transfer, ground charging and wireless power delivery in discrete time.

## Compare scheduling policies

Run `python -m mutado.experiment --wpt both` to compare weighted, nearest and random dispatch with and without wireless charging. [See the model and 60 trial results](docs/experiments.md).

## Run the original benchmark

Use Python 3.10 or newer from the repository root. Everything runs on the standard library.

```bash
git clone https://github.com/hareeeooom-afk/MU-TADO.git
cd MU-TADO
python -m mutado
python -m mutado --live --logs --ticks 10 --nodes 12 --tasks 24 --drones 3
python -m mutado --seed 42 --csv run.csv
python -m unittest -v
```

Running `python -m mutado` prints a summary. For a standalone command, run `python -m pip install .` inside a virtual environment and use `mutado --help`. Use a UTF-8 terminal for the live map. It shows drones, stations and sensors, with detailed readings for a subset of devices. CSV export requires a new filename. Run `python -m mutado --help` for all options.

## Baseline experiment

With seed 42, ten drones serve 100 sensors sharing 200 requests. The last request finishes at tick 26. All 100 sensors remain online through tick 100.

| Tick | Completed requests | Completion |
| ---: | ---: | ---: |
| 1 | 10 | 5% |
| 10 | 100 | 50% |
| 20 | 185 | 92.5% |
| 26 | 200 | 100% |

[Inspect all 100 ticks](docs/example.csv). To explore how location affects completion, repeat the CSV command with different seeds and compare the first tick at which each run reaches 100%.

## How assignment works

Each online sensor broadcasts pending requests. Available drones within range and above 30% battery compete for each request. The score weights normalized battery at 35%, data rate at 45% and proximity at 20%. A low-health bonus applies equally to every candidate for the same sensor, so it does not change their ranking.

The model measures completion by transferred data. CPU cycles and deadlines are recorded but do not determine completion. Treat the results as simulated throughput under these assumptions. The baseline alone cannot establish real-world performance or deadline compliance.

## Code map

| Path | Purpose |
| --- | --- |
| [scenario.py](mutado/scenario.py) | Randomized placement, initial charge and request generation |
| [engine.py](mutado/engine.py) | Movement, battery accounting, charging and scheduling |
| [display.py](mutado/display.py) | Terminal map and battery indicators |
| [__main__.py](mutado/__main__.py) | Command line, tick loop and CSV output |
| [tests](tests/) | Reference comparisons, progress and range checks |
| [archive](archive/) | Six unchanged prototypes from the capstone, including the reference implementation TESTVISUAL2.py |

The GitHub Actions workflow runs the tests and a short live simulation on pushes and pull requests.
