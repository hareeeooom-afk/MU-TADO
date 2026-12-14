"""Paired scheduling trials using the original fleet and charging model."""

import argparse
import csv
import random
from dataclasses import dataclass
from statistics import mean

from .engine import ENERGY_PER_MB, Request, UAVStatus
from .scenario import build

POLICIES = ("weighted", "nearest", "random")
CPU_PER_TICK = 20.0


@dataclass
class Job:
    request: Request
    arrival: int
    due: int
    upload: float
    compute: float
    owner: int | None = None

    def serve(self, rate):
        """Use a tick for either transmission or execution."""
        if self.upload > 0:
            self.upload = max(0, self.upload - rate)
        else:
            self.compute = max(0, self.compute - CPU_PER_TICK)
        return self.upload == self.compute == 0


def workload(fleet, ticks, rng):
    jobs = []
    for node in fleet.iot_nodes:
        for req in node.request_queue.values():
            arrival = rng.randint(1, ticks)
            req.priority = rng.randint(1, 3)
            due = arrival + rng.randint(6, 24) - 1
            req.deadline = due
            jobs.append(
                Job(req, arrival, due, req.data_to_offload, req.cpu_cycles_needed)
            )
        node.request_queue.clear()
    return sorted(jobs, key=lambda j: j.arrival, reverse=True)


def order(job):
    return job.due, -job.request.priority, job.request.id


def select(fleet, node, free, policy, rng):
    candidates = []
    for drone in free.values():
        distance = fleet.calculate_real_distance((node.x, node.y), (drone.x, drone.y))
        if distance <= node.radius:
            candidates.append((drone, distance))
    if not candidates:
        return None
    if policy == "random":
        return rng.choice(candidates)[0]
    if policy == "nearest":
        return min(candidates, key=lambda pair: pair[1])[0]
    return max(
        candidates,
        key=lambda pair: fleet.calculate_utility(pair[0], node, pair[1], node.radius),
    )[0]


def trial(seed, policy, drones=10, nodes=100, tasks=800, ticks=300, wpt=True):
    """Return one summary. Keep placement, arrivals and random dispatch independent."""
    if policy not in POLICIES:
        raise ValueError(policy)
    state = random.getstate()
    try:
        random.seed(seed)
        fleet = build(drones, nodes, tasks)
    finally:
        random.setstate(state)
    arrivals = workload(fleet, ticks, random.Random(f"work:{seed}"))
    rng = random.Random(f"dispatch:{seed}")
    for u in fleet.uavs:
        u.data_rate = (10, 20, 30)[u.id % 3]

    active = []
    elapsed = []
    missed = 0
    for tick in range(1, ticks + 1):
        fleet.frame_logs.clear()
        for u in fleet.uavs:
            u.step_kinematics()
        for node in fleet.iot_nodes:
            node.update_physics(1)
        fleet.handle_charging()
        if wpt:
            fleet.handle_wireless_power_transfer()
        while arrivals and arrivals[-1].arrival == tick:
            active.append(arrivals.pop())

        free = {
            u.id: u for u in fleet.uavs if u.battery_level > 30 and u.is_available()
        }
        for job in active:
            if job.owner is not None:
                owner = fleet.uavs[job.owner]
                source = fleet.iot_nodes[job.request.source_iot_id]
                disconnected = job.upload > 0 and (
                    source.is_dead
                    or fleet.calculate_real_distance(
                        (source.x, source.y), (owner.x, owner.y)
                    )
                    > source.radius
                )
                if owner.status == UAVStatus.CHARGING or disconnected:
                    job.owner = None
                else:
                    free.pop(job.owner, None)
        remaining = []
        for job in sorted(active, key=order):
            node = fleet.iot_nodes[job.request.source_iot_id]
            if job.owner is None and free and (not node.is_dead or not job.upload):
                u = select(fleet, node, free, policy, rng)
                if u:
                    job.owner = u.id
                    del free[u.id]
            if job.owner is not None:
                u = fleet.uavs[job.owner]
                before = job.upload
                finished = job.serve(u.data_rate)
                u.battery_level -= (before - job.upload) * ENERGY_PER_MB
                if finished:
                    elapsed.append(tick - job.arrival + 1)
                    continue
            if tick == job.due:
                missed += 1
            else:
                remaining.append(job)
        active = remaining
    return dict(
        seed=seed,
        policy=policy,
        wpt=wpt,
        drones=drones,
        nodes=nodes,
        tasks=tasks,
        ticks=ticks,
        completed=len(elapsed),
        expired=missed,
        unfinished=len(active),
        mean_latency=round(mean(elapsed), 2) if elapsed else None,
        online=sum(not n.is_dead for n in fleet.iot_nodes),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name, value in dict(
        seed=42, runs=3, drones=10, nodes=100, tasks=800, ticks=300
    ).items():
        parser.add_argument("--" + name, type=int, default=value)
    parser.add_argument("--wpt", choices=("on", "off", "both"), default="on")
    parser.add_argument("--csv", metavar="PATH")
    args = parser.parse_args()
    if min(args.runs, args.drones, args.nodes, args.tasks, args.ticks) < 1:
        parser.error("Counts must be positive")
    modes = [True, False] if args.wpt == "both" else [args.wpt == "on"]
    rows = []
    print("Policy    WPT   Completed    Expired Unfinished     Online")
    for enabled in modes:
        for policy in POLICIES:
            group = [
                trial(
                    seed,
                    policy,
                    args.drones,
                    args.nodes,
                    args.tasks,
                    args.ticks,
                    enabled,
                )
                for seed in range(args.seed, args.seed + args.runs)
            ]
            rows.extend(group)
            print(
                f"{policy:9} {('on' if enabled else 'off'):4}",
                *(
                    f"{mean(r[k] for r in group):10.1f}"
                    for k in ("completed", "expired", "unfinished", "online")
                ),
            )
    if args.csv:
        try:
            with open(args.csv, "x", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
        except OSError as error:
            parser.error(str(error))


if __name__ == "__main__":
    main()
