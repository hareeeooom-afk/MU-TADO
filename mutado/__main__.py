"""Run a seeded MU-TADO experiment."""

import argparse
import csv
import random
import time
from contextlib import ExitStack

from .display import render
from .scenario import build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key, default in dict(
        drones=10, nodes=100, tasks=200, ticks=100, seed=42
    ).items():
        parser.add_argument("--" + key, type=int, default=default)
    parser.add_argument("--live", action="store_true", help="Show ten grid snapshots")
    parser.add_argument("--logs", action="store_true", help="Print per-tick events")
    parser.add_argument(
        "--csv", metavar="PATH", help="Write per-tick metrics to a new file"
    )
    args = parser.parse_args()
    if min(args.nodes, args.drones, args.tasks, args.ticks) < 1:
        parser.error("Counts must be positive")
    random.seed(args.seed)
    fleet = build(args.drones, args.nodes, args.tasks)
    with ExitStack() as stack:
        if args.csv:
            try:
                writer = csv.writer(
                    stack.enter_context(open(args.csv, "x", newline=""))
                )
            except OSError as error:
                parser.error(str(error))
            writer.writerow(
                ["tick", "online_nodes", "completed_tasks", "completion_percent"]
            )
        for tick in range(1, args.ticks + 1):
            fleet.step_simulation_frame()
            online = sum(not n.is_dead for n in fleet.iot_nodes)
            done = fleet.completed_tasks
            percent = 100 * done / args.tasks
            if args.csv:
                writer.writerow([tick, online, done, round(percent, 3)])
            if args.logs:
                for event in fleet.frame_logs:
                    print(f"[{tick}] {event}")
            if args.live:
                if tick * 10 // args.ticks != (tick - 1) * 10 // args.ticks:
                    render(fleet, tick, args.ticks)
                time.sleep(0.2)
    print(
        f"Tick {tick} | Online {online}/{args.nodes} | Completed {done}/{args.tasks} ({percent:.1f}%)"
    )


if __name__ == "__main__":
    main()
