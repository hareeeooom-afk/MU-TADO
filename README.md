# MU-TADO

**Multi-UAV task offloading and wireless charging for IoT networks**

[![Simulation tests](https://github.com/hareeeooom-afk/MU-TADO/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/hareeeooom-afk/MU-TADO/actions/workflows/tests.yml)
![Python 3.10 or later](https://img.shields.io/badge/Python-3.10%2B-236497)
![Runtime dependencies](https://img.shields.io/badge/runtime-standard%20library-00766c)

How much computing work can a drone fleet finish while keeping battery-powered sensors online? MU-TADO simulates drones that accept sensor data, process requests, share unfinished work and transfer energy back to sensors. Each drone also needs time to recharge.

[Quick start](#quick-start) · [Upgrades](#what-changed) · [Architecture](#how-the-simulation-works) · [Results](#experiment-results) · [System guide PDF](docs/system-guide.pdf) · [Upgrade guide PDF](docs/upgrade-guide.pdf)

![With charging enabled, 90.2 sensors stayed online and 363.4 jobs finished on time on average. With charging disabled, the means were 58.0 and 407.8.](docs/charging.svg)

In the weighted scheduling experiment, wireless charging kept **32.2 more sensors online** on average while **44.4 fewer jobs** finished by their deadlines. These figures describe a simulated workload with 100 sensors, 10 drones and 800 jobs.

## Quick start

Use Python 3.10 or later. Run both modes from the repository root without installing any dependencies.

```bash
git clone https://github.com/hareeeooom-afk/MU-TADO.git
cd MU-TADO
python -m mutado
python -m mutado.experiment --wpt both
```

**Watch a small fleet** in a UTF-8 terminal. The map shows drones, sensors and charging stations. Event logs trace assignments, transfers and recharging.

```bash
python -m mutado --live --logs --drones 3 --nodes 12 --tasks 24 --ticks 10
```

**Reproduce the published experiments** using fresh output filenames. Both commands refuse to overwrite existing files.

```bash
python -m mutado --seed 42 --csv baseline.csv
python -m mutado.experiment --seed 42 --runs 10 --wpt both --csv trials.csv
```

<details>
<summary>Installation and command options</summary>

Inside a virtual environment, run `python -m pip install .` to install `mutado` and `mutado-compare`. Both accept `--help`.

| Option | Original benchmark | Scheduling experiment |
| --- | --- | --- |
| `--drones` / `--nodes` | 10 / 100 | 10 / 100 |
| `--tasks` / `--ticks` | 200 / 100 | 800 / 300 |
| `--seed` | 42 | First seed, default 42 |
| `--csv PATH` | One row per tick | One row per trial |
| `--live` / `--logs` | Map snapshots / event stream | Unavailable |
| `--runs` | Single run | 3 consecutive seeds by default |
| `--wpt` | Always enabled | `on` (default), `off` or `both` |

</details>

## What changed

The scheduling upgrade adds a separate experiment mode. The [original v0.1.0 benchmark](https://github.com/hareeeooom-afk/MU-TADO/tree/v0.1.0) remains available through `python -m mutado`.

| Feature | Original benchmark | Scheduling experiment |
| --- | --- | --- |
| Demand | Fixed initial backlog | Jobs arrive throughout the run |
| Scheduling | Sensor order, six queue slots per drone | Earliest deadline first, then higher priority and lower job ID |
| Dispatch | Weighted score | Weighted, nearest and seeded random policies |
| Service | 95 MB per tick | Upload at 10, 20 or 30 MB per tick, then 20 CPU units per tick |
| Interruptions | Peer handover during charging | Save progress and reassign after charging or upload link loss |
| Evaluation | Cumulative completions and live sensors | On-time completions, expirations, unfinished jobs, latency and survival |

## How the simulation works

```mermaid
flowchart LR
    S[IoT sensors] -->|Requests and data| U[UAV fleet]
    U -->|Results and wireless power| S
    U -->|Unfinished work| D[Other available UAVs]
    G[Five ground stations] -->|Battery recharge| U
    M[Simulation controller] -->|Dispatch and timing| U
    M -->|Health updates| S
```

Each tick advances drone positions, drains sensor batteries, handles ground charging and optionally delivers wireless power. The scheduler then assigns and serves requests.

- **Eligibility.** New work requires an available drone above 30% battery within 8,500 m of the sensor. Drones at or below 25% return to a ground station.
- **Weighted dispatch.** The score combines battery (35%), data rate (45%) and proximity (20%) with a sensor health bonus. The bonus is equal across candidates for one sensor. In the original mode, every drone also has the same rate.
- **Deadline accounting.** A job can finish on its deadline tick. Remaining jobs expire at their deadline or count as unfinished if the run ends earlier. Mean latency includes successful jobs only.

[Read the equations and worked examples](docs/system-guide.pdf) · [Explore the scheduling model](docs/experiments.md)

## Experiment results

Each row averages ten trials with seeds 42–51. The three policies receive matching workloads for each seed. Turning wireless power transfer (WPT) off leaves ground charging available.

| Dispatch | WPT | Completed | Expired | Unfinished | Online sensors |
| --- | --- | ---: | ---: | ---: | ---: |
| Weighted | On | 363.4 | 402.4 | 34.2 | 90.2 |
| Nearest | On | **371.1** | 394.4 | 34.5 | 90.2 |
| Random | On | 368.6 | 396.6 | 34.8 | 90.2 |
| Weighted | Off | 407.8 | 366.2 | 26.0 | 58.0 |
| Nearest | Off | 409.8 | 364.7 | 25.5 | 58.0 |
| Random | Off | **410.4** | 363.6 | 26.0 | 58.0 |

Nearest led with WPT on. Random narrowly led with WPT off. These runs do not establish a universal winner. [Inspect all 60 trials](docs/comparison.csv).

> **Why does the original benchmark reach 100%?** Seed 42 clears all 200 jobs by tick 26. Each fits in one processing tick and no further jobs arrive. Even the weakest sensor can survive 100 ticks without charging. The upgraded experiment introduces ongoing demand, CPU delays and deadlines. Compare policies within the same mode. [View baseline data](docs/example.csv)

### Model limits

Ticks and battery units are abstract. Drones follow cyclic waypoints and relocate instantly to charging stations. The model assumes free handovers and immediate result delivery. CPU work adds time without a separate energy cost. Field performance would require calibrated mobility, radio and energy measurements.

## Code and verification

| Path | Purpose |
| --- | --- |
| [Engine](mutado/engine.py) · [Scenario](mutado/scenario.py) | Devices, mobility, energy rules and seeded workload generation |
| [Experiments](mutado/experiment.py) | Dispatch policies, deadlines, staged service and paired comparisons |
| [CLI](mutado/__main__.py) · [Display](mutado/display.py) | Original benchmark, event logs and terminal map |
| [Tests](tests/) · [CI](.github/workflows/tests.yml) | Reference checks, repeatability, deadline handling and CLI tests |
| [Documentation](docs/) · [Archive](archive/) | Guides, measured outputs and six original prototypes |

Run `python -m unittest -v` from the repository root. GitHub Actions runs the suite on Python 3.10, 3.12 and 3.14.
