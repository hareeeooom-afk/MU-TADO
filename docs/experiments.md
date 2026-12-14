# Scheduling under sustained demand

How many requests finish by their deadlines, and how many sensors survive? Run the same fleet and workload under each dispatch rule to compare both outcomes.

```bash
python -m mutado.experiment --runs 10 --wpt both --csv results.csv
```

Use a fresh filename. The installed command is `mutado-compare`. Defaults are three consecutive seeds starting at 42, charging enabled, 10 drones, 100 sensors, 800 jobs and 300 ticks. Use `--help` for overrides. The original `python -m mutado` benchmark remains separate.

## Results for seeds 42–51

Each row averages ten runs. [Download all 60 trial summaries](comparison.csv).

| Dispatch | Wireless power | Completed | Expired | Unfinished | Online sensors |
| --- | --- | ---: | ---: | ---: | ---: |
| Weighted | On | 363.4 | 402.4 | 34.2 | 90.2 |
| Nearest | On | 371.1 | 394.4 | 34.5 | 90.2 |
| Random | On | 368.6 | 396.6 | 34.8 | 90.2 |
| Weighted | Off | 407.8 | 366.2 | 26.0 | 58.0 |
| Nearest | Off | 409.8 | 364.7 | 25.5 | 58.0 |
| Random | Off | 410.4 | 363.6 | 26.0 | 58.0 |

With weighted dispatch, wireless charging kept 32.2 more sensors online on average while 44.4 fewer jobs finished. Transferring energy drains drone batteries and can interrupt service. These outcomes depend on synthetic parameters. Small differences between policies need more trials before drawing conclusions.

## How to interpret a trial

- Each seed fixes placement, paths, initial batteries and requests. Separate random streams control arrival times and random dispatch. Jobs arrive uniformly across the run with 6–24 ticks to finish.
- Waiting jobs compete in earliest deadline order. Higher priority (1–3) breaks ties, then lower task ID. A free drone above 30% charge can start one in-range job. Weighted dispatch scores battery, rate and proximity with the original weights. Nearest minimizes distance. Random samples uniformly.
- Each drone serves one job at a time. Uploads consume 10, 20 or 30 MB per tick by drone ID. Execution starts the following tick and consumes 20 abstract CPU units per tick. Service continues until completion, charging or loss of contact during upload. Interrupted jobs retain progress and rejoin dispatch. Reassignment requires a drone within the original sensor radius. A finished upload can continue computing after sensor failure.
- The deadline tick counts. Expired jobs leave the system. Unfinished jobs still have time remaining when the experiment stops. These counts plus completions sum to the workload. Mean latency counts ticks from arrival through completion for successful jobs only. A blank means no completions.
- The original movement, station relocation and wireless power rules still apply. The experiment assumes free checkpoint transfer, no separate CPU energy charge, and immediate result delivery. Rates and energy units are illustrative. The original mode uses queues and different processing rules, so compare policies within experiment mode.
