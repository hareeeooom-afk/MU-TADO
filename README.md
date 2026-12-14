<h1 align="center">
  <img src="docs/images/network.svg" width="100%" alt="MU-TADO — Multi-UAV task offloading and wireless charging for IoT networks">
</h1>

<p align="center">
  <a href="https://github.com/hareeeooom-afk/MU-TADO/actions/workflows/tests.yml"><img alt="Simulation tests" src="https://github.com/hareeeooom-afk/MU-TADO/actions/workflows/tests.yml/badge.svg?branch=main"></a>
  <a href="pyproject.toml"><img alt="Python 3.10 or later" src="https://img.shields.io/badge/Python-3.10%2B-27628c"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#follow-one-request">Handover replay</a> ·
  <a href="#experiment-results">Results</a> ·
  <a href="#how-it-works">Architecture</a> ·
  <a href="#guides-and-source">Guides and source</a>
</p>

**How much work can a drone fleet finish while keeping sensors online?** In MU-TADO, drones process data for IoT sensors and send power back to keep them online. This Python simulator lets you follow a job between drones and compare how three scheduling policies balance deadlines and sensor survival.

## Quick start

You need **Python 3.10+** and Git. Both modes use only the Python standard library.

```bash
git clone https://github.com/hareeeooom-afk/MU-TADO.git
cd MU-TADO
python -m mutado
```

With the default seed of 42, ten drones finish all 200 requests by tick 26. The benchmark tracks the sensors through tick 100.

```text
Tick 100 | Online 100/100 | Completed 200/200 (100.0%)
```

| To explore | Run |
| --- | --- |
| Watch the fleet in a UTF-8 terminal | `python -m mutado --live --ticks 10` |
| Trace individual requests | `python -m mutado --logs --ticks 17` |
| Compare both charging settings | `python -m mutado.experiment --wpt both` |

<details>
<summary><strong>Installation, command options and CSV exports</strong></summary>

For installed commands, run `python -m pip install .` inside a virtual environment. Use `mutado --help` for the benchmark and `mutado-compare --help` for experiments. If your system names the Python executable `python3`, use that in the examples.

| Option | Benchmark | Experiment |
| --- | --- | --- |
| `--drones` / `--nodes` | 10 / 100 | 10 / 100 |
| `--tasks` / `--ticks` | 200 / 100 | 800 / 300 |
| `--seed` | 42 | First seed, default 42 |
| `--runs` | Single run | 3 consecutive seeds by default |
| `--wpt` | Always on | `on` (default), `off` or `both` |
| `--live` / `--logs` | Map snapshots / event log | Unavailable |
| `--csv PATH` | One row per tick | One row per trial |

Try a smaller fleet with `python -m mutado --live --drones 3 --nodes 12 --tasks 24 --ticks 10`.

Choose a fresh filename for each export. Both commands protect existing files. For example, `python -m mutado --csv baseline.csv` reproduces the [100-tick reference data](docs/example.csv).

</details>

## Follow one request

At tick 10, a **33 MB request** reaches the front of UAV 2’s queue. One tick later, the drone stops to recharge. Watch the gold cell move to the back of UAV 0’s queue.

<p align="center">
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/images/handover.png">
  <img src="docs/images/handover.gif" width="100%" alt="Task 5168 enters UAV 2’s queue at tick 6, transfers to UAV 0 at tick 11 and returns to sensor 58 at tick 17.">
</picture>
</p>

*Replay from the seed-42 benchmark, sampled at the end of each tick after charging. The CLI displays a text map and event log.* [View tick 11](docs/images/handover.png)

| Tick | What happens to task 5168 |
| ---: | --- |
| **6** | Sensor 58 finds one eligible drone. UAV 2 accepts the request. |
| **11** | UAV 2 hands the job to UAV 0. Five jobs are already ahead of it. |
| **17** | UAV 0 finishes the job and returns the result to sensor 58. |

## Experiment results

**Can more sensors stay online without sacrificing deadlines?** Across all 30 matched comparisons, turning on wireless power transfer (WPT) kept more sensors online but reduced on-time completions. With weighted dispatch alone, the average change was **32.2 more sensors online** and **44.4 fewer jobs completed on time**.

![Weighted dispatch across seeds 42–51. For each seed, charging kept 26 to 39 additional sensors online and reduced on-time completions by 14 to 77 jobs.](docs/charging.svg)

Each line connects two runs with the same seed. The fleet starts with **10 drones, 100 sensors and 5 ground stations**. It receives 800 jobs over 300 ticks. Ground stations recharge drones in both settings.

### Reproduce all 60 trials

```bash
python -m mutado.experiment --seed 42 --runs 10 --wpt both --csv trials.csv
```

The experiment repeats each workload for three dispatch policies and two power settings. The table shows mean counts across seeds 42–51.

| Dispatch policy | On-time jobs with WPT | On-time jobs without WPT |
| --- | ---: | ---: |
| Weighted | 363.4 | 407.8 |
| Nearest | **371.1** | 409.8 |
| Random | 368.6 | **410.4** |

With WPT on, the nearest-drone policy completed the most jobs in seven of ten seeds and tied for first in another. With WPT off, random selection beat the nearest-drone policy by just 0.6 jobs on average.

<details>
<summary><strong>Full results, latency and outcome definitions</strong></summary>

| Dispatch | WPT | Completed | Expired | Unfinished | Online sensors |
| --- | --- | ---: | ---: | ---: | ---: |
| Weighted | On | 363.4 | 402.4 | 34.2 | 90.2 |
| Nearest | On | 371.1 | 394.4 | 34.5 | 90.2 |
| Random | On | 368.6 | 396.6 | 34.8 | 90.2 |
| Weighted | Off | 407.8 | 366.2 | 26.0 | 58.0 |
| Nearest | Off | 409.8 | 364.7 | 25.5 | 58.0 |
| Random | Off | 410.4 | 363.6 | 26.0 | 58.0 |

- **Completed** jobs finish by the end of their deadline tick. **Expired** jobs miss it. **Unfinished** jobs still have time left when the simulation stops. The three counts sum to 800 in each trial.
- **Online sensors** have energy left at the last tick. The wireless charging rule visits sensors in a fixed order independently of job dispatch.
- **Mean latency** in the CSV counts ticks from arrival through completion, inclusive, for completed jobs only. A blank means no jobs finished.

[Inspect all 60 trials](docs/comparison.csv) · [Read the experiment design](docs/experiments.md)

</details>

> [!IMPORTANT]
> **Why the benchmark reaches 100%.** Its entire workload arrives at startup. Every job fits in one service tick, and even the weakest sensor can survive 100 ticks without charging. The experiment adds ongoing demand, CPU time and deadlines. Compare policies within the same mode and seed.

## How it works

```mermaid
flowchart LR
    S[IoT sensors] -->|Upload requests| U[UAV fleet]
    U -->|Return results| S
    U -.->|Wireless power| S
    G[Ground stations] -->|Recharge drones| U
    C[Simulation controller] -->|Assign and reassign jobs| U
    C -->|Track battery health| S
```

Each tick moves the drones, drains sensor batteries, applies charging, then assigns and serves jobs. A drone at or below 25% battery returns to a station. New assignments require an available drone above 30% within 8,500 metres of the sensor.

### What the scheduling upgrade changes

| Decision | [Original benchmark](https://github.com/hareeeooom-afk/MU-TADO/tree/v0.1.0) | Scheduling experiment |
| --- | --- | --- |
| When does work arrive? | All jobs at startup | Random arrivals with 6–24 ticks to finish |
| Who goes first? | Sensor order, up to six jobs per drone | Earliest deadline, then higher priority, then lower job ID |
| Which drone serves it? | Highest weighted score | Weighted, nearest or seeded random selection |
| What takes time? | One job at up to 95 MB per tick | One active job per drone. Upload at 10, 20 or 30 MB per tick, then compute at 20 CPU units per tick |
| What if service stops? | Transfer queued work to an eligible peer or retry later | Save progress and return the job to dispatch if the drone charges or the upload link drops |

<details>
<summary><strong>Weighted score and a worked deadline example</strong></summary>

The controller chooses the eligible drone with the highest score.

```text
score = 0.35 × (battery / 100)
      + 0.45 × (rate / 95)
      + 0.20 × (1 − distance / sensor radius)
      + sensor health bonus
```

The health bonus is identical for all drones competing for one sensor. All benchmark drones have the same data rate, so only distance and battery affect their ranking. The experiment varies the rate by drone.

A 40 MB job with 60 CPU units takes two upload ticks at 20 MB per tick, then three compute ticks. If it arrives at tick 12 and is due at tick 17, it can wait one tick and still finish on time.

</details>

**Model limits.** Ticks and battery units are abstract. Drones move along cyclic paths and relocate instantly to charging stations. Transfers between drones and result delivery have no modeled cost. CPU work adds time without a separate energy charge. The results describe a synthetic network and require field calibration before deployment.

## Guides and source

| Start here | What you’ll find |
| --- | --- |
| [System guide · PDF](docs/system-guide.pdf) | Architecture, energy equations, utility scoring and the original benchmark |
| [Upgrade guide · PDF](docs/upgrade-guide.pdf) | Arrival model, interrupted jobs, deadlines and policy comparisons |
| [Scenario](mutado/scenario.py) · [Engine](mutado/engine.py) | Seeded placement, flight, sensor health and charging |
| [Experiment runner](mutado/experiment.py) | Workload generation, dispatch rules, CPU service and metrics |
| [Benchmark CLI](mutado/__main__.py) · [Terminal map](mutado/display.py) | Baseline execution, event logs and device telemetry |
| [Tests](tests/) · [GitHub Actions](.github/workflows/tests.yml) · [Original prototypes](archive/) | Regression checks, supported Python versions and six early implementations |

Run `python -m unittest -v` from the repository root. GitHub Actions checks Python 3.10, 3.12 and 3.14.

[Back to quick start ↑](#quick-start)
