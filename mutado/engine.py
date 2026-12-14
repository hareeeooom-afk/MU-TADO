"""Discrete-time fleet, sensor and task models."""

import math
import random
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Tuple

METERS_PER_GRID_UNIT = 10.0
ENERGY_PER_METER = 0.005
ENERGY_PER_MB = 0.0005

NODE_BATTERY_DECAY_RATE = 0.2
WIRELESS_CHG_RATE_TO_NODE = 8.5
DRONE_ENERGY_LOSS_FOR_WPT = 1.5


class TaskStatus(Enum):
    PENDING = 0
    ASSIGNED = 1
    PROCESSING = 2
    COMPLETED = 3
    OFFLOADING = 4


class UAVStatus(Enum):
    IDLE = 0
    WORKING = 1
    MOVING_TO_CHARGE = 2
    CHARGING = 3
    BEAMING_ENERGY = 4


@dataclass
class Request:
    id: int
    data_to_offload: float
    cpu_cycles_needed: float
    priority: int
    deadline: float
    source_iot_id: int
    status: TaskStatus = TaskStatus.PENDING
    assigned_uav: Optional[int] = None
    progress: float = 0.0


class ChargingStation:
    def __init__(self, station_id: int, x: float, y: float, charging_rate: float):
        self.id = station_id
        self.x = x
        self.y = y
        self.charging_rate = charging_rate
        self.charging_radius = 2500.0

    def is_in_range(self, uav_x: float, uav_y: float) -> bool:
        dist = math.sqrt(
            ((self.x - uav_x) * METERS_PER_GRID_UNIT) ** 2
            + ((self.y - uav_y) * METERS_PER_GRID_UNIT) ** 2
        )
        return dist <= self.charging_radius


class IoTNode:
    def __init__(
        self, node_id: int, x: float, y: float, radius: float, initial_energy: float
    ):
        self.id = node_id
        self.x = x
        self.y = y
        self.radius = radius
        self.request_queue: Dict[int, Request] = {}
        self.max_energy = 100.0
        self.current_energy = initial_energy
        self.level_of_health = self.current_energy / self.max_energy
        self.is_dead = False

    def receive_request(self, request: Request):
        self.request_queue[request.id] = request

    def update_physics(self, time_step: float):
        if self.is_dead:
            return
        self.current_energy -= NODE_BATTERY_DECAY_RATE * time_step
        if self.current_energy <= 0:
            self.current_energy = 0.0
            self.is_dead = True

        self.level_of_health = self.current_energy / self.max_energy
        if self.level_of_health < 0.30:
            for req in self.request_queue.values():
                if req.status == TaskStatus.PENDING:
                    req.priority = 3


class UAV:
    def __init__(
        self,
        uav_id: int,
        x: float,
        y: float,
        operational_radius: float,
        initial_battery: float,
    ):
        self.id = uav_id
        self.x = x
        self.y = y
        self.radius = operational_radius
        self.battery_level = initial_battery
        self.max_energy = 100.0
        self.speed = 50.0
        self.data_rate = 95.0
        self.request_queue: Dict[int, Request] = {}
        self.status = UAVStatus.IDLE
        self.path = self.generate_cyclic_trajectory(x, y)
        self.current_path_index = 0

    def generate_cyclic_trajectory(
        self, start_x: float, start_y: float
    ) -> List[Tuple[float, float]]:
        waypoints = [(start_x, start_y)]
        for _ in range(4):
            waypoints.append(
                (random.uniform(100.0, 1900.0), random.uniform(100.0, 1900.0))
            )
        waypoints.append((start_x, start_y))
        return waypoints

    def step_kinematics(self) -> Optional[str]:
        if self.status in [UAVStatus.CHARGING, UAVStatus.MOVING_TO_CHARGE]:
            return None

        if self.current_path_index < len(self.path):
            target_x, target_y = self.path[self.current_path_index]
            dx = target_x - self.x
            dy = target_y - self.y
            distance = math.sqrt(dx**2 + dy**2)

            old_x, old_y = self.x, self.y
            if distance <= self.speed:
                self.x, self.y = target_x, target_y
                self.current_path_index += 1
            else:
                self.x += (dx / distance) * self.speed
                self.y += (dy / distance) * self.speed

            step_dist_meters = math.sqrt(
                ((self.x - old_x) * METERS_PER_GRID_UNIT) ** 2
                + ((self.y - old_y) * METERS_PER_GRID_UNIT) ** 2
            )
            self.battery_level -= step_dist_meters * ENERGY_PER_METER
            if self.battery_level < 0:
                self.battery_level = 0.0

            return f"[NAV] UAV-{self.id} -> ({self.x:.1f}, {self.y:.1f}) | Batt: {self.battery_level:.1f}%"
        else:
            self.current_path_index = 0
            return None

    def is_available(self) -> bool:
        return len(self.request_queue) < 6 and self.status in [
            UAVStatus.IDLE,
            UAVStatus.WORKING,
        ]


# =====================================================================
# CORE SIMULATION ORCHESTRATOR
# =====================================================================
class UnifiedTaskManager:
    def __init__(self, weights: Tuple[float, float, float]):
        self.alpha, self.beta, self.gamma = weights
        self.uavs: List[UAV] = []
        self.iot_nodes: List[IoTNode] = []
        self.charging_stations = [
            ChargingStation(station_id=1, x=500.0, y=500.0, charging_rate=35.0),
            ChargingStation(station_id=2, x=1500.0, y=1500.0, charging_rate=45.0),
            ChargingStation(station_id=3, x=1900.0, y=1900.0, charging_rate=45.0),
            ChargingStation(station_id=4, x=1600.0, y=1300.0, charging_rate=45.0),
            ChargingStation(station_id=5, x=1500.0, y=500.0, charging_rate=45.0),
        ]
        self.completed_tasks = 0
        self.total_tasks = 0
        self.frame_logs: List[str] = []

    def calculate_real_distance(
        self, p1: Tuple[float, float], p2: Tuple[float, float]
    ) -> float:
        return math.sqrt(
            ((p2[0] - p1[0]) * METERS_PER_GRID_UNIT) ** 2
            + ((p2[1] - p1[1]) * METERS_PER_GRID_UNIT) ** 2
        )

    def calculate_utility(
        self, uav: UAV, iot_node: IoTNode, distance: float, max_range: float
    ) -> float:
        energy_term = self.alpha * (uav.battery_level / 100.0)
        data_rate_term = self.beta * (uav.data_rate / 95.0)
        distance_term = (
            self.gamma * (max_range - distance) / max_range if max_range > 0 else 0
        )
        node_health_incentive = (
            0.5 * (1.0 - iot_node.level_of_health)
            if iot_node.level_of_health < 0.35
            else 0.0
        )
        return energy_term + data_rate_term + distance_term + node_health_incentive

    def handle_charging(self):
        for uav in self.uavs:
            if uav.battery_level <= 25.0 and uav.status != UAVStatus.CHARGING:
                uav.status = UAVStatus.MOVING_TO_CHARGE
                nearest_station = min(
                    self.charging_stations,
                    key=lambda cs: math.hypot(uav.x - cs.x, uav.y - cs.y),
                )
                uav.x, uav.y = nearest_station.x, nearest_station.y
                self.frame_logs.append(
                    f"[CHARGE-ROUTE] UAV-{uav.id} routing to Station-{nearest_station.id} (Low Battery)"
                )

            if uav.status in [UAVStatus.MOVING_TO_CHARGE, UAVStatus.CHARGING]:
                for station in self.charging_stations:
                    if station.is_in_range(uav.x, uav.y):
                        uav.status = UAVStatus.CHARGING
                        uav.battery_level = min(
                            100.0, uav.battery_level + station.charging_rate
                        )
                        self.frame_logs.append(
                            f"[DOCK-STATION-{station.id}] UAV-{uav.id} charging -> Batt: {uav.battery_level:.1f}%"
                        )
                        if uav.battery_level >= 98.0:
                            uav.status = UAVStatus.IDLE
                            self.frame_logs.append(
                                f"[CHARGE-COMPLETE] UAV-{uav.id} fully replenished. Returning to wing operations."
                            )
                        break

    def handle_wireless_power_transfer(self):
        for uav in self.uavs:
            if uav.battery_level > 30.0 and uav.status in [
                UAVStatus.IDLE,
                UAVStatus.WORKING,
            ]:
                for node in self.iot_nodes:
                    if node.is_dead or node.level_of_health >= 0.85:
                        continue
                    dist_meters = self.calculate_real_distance(
                        (uav.x, uav.y), (node.x, node.y)
                    )
                    if dist_meters <= node.radius:
                        uav.status = UAVStatus.BEAMING_ENERGY
                        node.current_energy = min(
                            90.0, node.current_energy + WIRELESS_CHG_RATE_TO_NODE
                        )
                        uav.battery_level -= DRONE_ENERGY_LOSS_FOR_WPT
                        self.frame_logs.append(
                            f"[WPT INTERCEPT] UAV-{uav.id} beaming energy to Node-{node.id}. Node Energy: {node.current_energy:.1f}%"
                        )
                        uav.status = UAVStatus.IDLE
                        break

    def handle_task_allocation_and_processing(self):
        # 1. BROADCAST & NEGOTIATE PHASE
        for node in self.iot_nodes:
            if node.is_dead:
                continue
            pending_tasks = [
                t for t in node.request_queue.values() if t.status == TaskStatus.PENDING
            ]
            for task in pending_tasks:
                best_uav = None
                max_utility = -float("inf")
                suitable_drones_count = 0

                self.frame_logs.append(
                    f"[CONCEPT-2 BROADCAST] Node-{node.id} broadcasting Request-{task.id} to ALL Drones..."
                )

                for uav in self.uavs:
                    if uav.battery_level > 30.0 and uav.is_available():
                        dist_meters = self.calculate_real_distance(
                            (uav.x, uav.y), (node.x, node.y)
                        )
                        if dist_meters <= node.radius:
                            suitable_drones_count += 1
                            utility = self.calculate_utility(
                                uav, node, dist_meters, node.radius
                            )
                            if utility > max_utility:
                                max_utility = utility
                                best_uav = uav

                if best_uav:
                    self.frame_logs.append(
                        f"[CONCEPT-2 REPLY] {suitable_drones_count} suitable drones found. UAV-{best_uav.id} (Batt: {best_uav.battery_level:.1f}%) connected to Node-{node.id}."
                    )
                    task.status = TaskStatus.ASSIGNED
                    task.assigned_uav = best_uav.id
                    best_uav.request_queue[task.id] = task
                    self.frame_logs.append(
                        f"[TRANSMISSION-UP] Node-{node.id} >> Transmitting Data ({task.data_to_offload:.1f}MB) >> UAV-{best_uav.id}"
                    )

        # 2. EMERGENCY HANDOFF PHASE
        for uav in self.uavs:
            if uav.status in [UAVStatus.CHARGING, UAVStatus.MOVING_TO_CHARGE]:
                for t_id, task in list(uav.request_queue.items()):
                    if task.status != TaskStatus.COMPLETED:
                        neighbors = [
                            o
                            for o in self.uavs
                            if o.id != uav.id
                            and o.is_available()
                            and o.battery_level > 40.0
                        ]
                        if neighbors:
                            target_uav = neighbors[0]
                            task.status = TaskStatus.OFFLOADING
                            task.assigned_uav = target_uav.id
                            target_uav.request_queue[task.id] = task
                            self.frame_logs.append(
                                f"[DRONE-TO-DRONE OFFLOAD] UAV-{uav.id} (Low Battery) >> Handing over Task-{task.id} >> UAV-{target_uav.id}"
                            )
                            del uav.request_queue[t_id]
                        else:
                            task.status = TaskStatus.PENDING
                            task.assigned_uav = None
                            del uav.request_queue[t_id]
                continue

            # 3. PROCESSING AND DOWNLINK PHASE
            active_tasks = [
                t
                for t in uav.request_queue.values()
                if t.status
                in [TaskStatus.ASSIGNED, TaskStatus.PROCESSING, TaskStatus.OFFLOADING]
            ]
            if active_tasks:
                uav.status = UAVStatus.WORKING
                current_task = active_tasks[0]
                current_task.status = TaskStatus.PROCESSING

                processing_step = min(
                    uav.data_rate, current_task.data_to_offload - current_task.progress
                )
                current_task.progress += processing_step
                uav.battery_level -= processing_step * ENERGY_PER_MB

                if current_task.progress >= current_task.data_to_offload:
                    current_task.status = TaskStatus.COMPLETED
                    self.completed_tasks += 1
                    uav.status = UAVStatus.IDLE

                    source_node = self.iot_nodes[current_task.source_iot_id]
                    if current_task.id in source_node.request_queue:
                        source_node.request_queue[
                            current_task.id
                        ].status = TaskStatus.COMPLETED

                    self.frame_logs.append(
                        f"[TRANSMISSION-DOWN] UAV-{uav.id} >> Returning Processed Task-{current_task.id} Result >> Node-{source_node.id}"
                    )
                    del uav.request_queue[current_task.id]
            else:
                if uav.status == UAVStatus.WORKING:
                    uav.status = UAVStatus.IDLE

    def step_simulation_frame(self):
        self.frame_logs.clear()
        for uav in self.uavs:
            nav_log = uav.step_kinematics()
            if nav_log and random.random() < 0.05:
                self.frame_logs.append(nav_log)

        for node in self.iot_nodes:
            node.update_physics(time_step=1.0)
        self.handle_charging()
        self.handle_wireless_power_transfer()
        self.handle_task_allocation_and_processing()

    # =====================================================================
    # VISUALIZATION ENGINE
    # =====================================================================
