import random
import time
import threading
import math
from enum import Enum
from dataclasses import dataclass
from typing import List, Tuple, Optional

# =====================================================================
# HIGH REALISM CONTROL PANEL (STRESS TEST PARAMETERS)
# =====================================================================
CONFIG_NODES_COUNT = 15        # Scaled up Nodes (Heavy IoT Density)
CONFIG_DRONES_COUNT = 2         # Scaled down Drones (Extreme Bottleneck)
CONFIG_TOTAL_TASKS = 35        # Dense incoming Task Packets
SIMULATION_TICKS = 40          # Extended time matrix to observe execution queues

# =====================================================================
# BLOCK 1: SYSTEM CONSTANTS & PHYSICAL MODEL SCALARS
# =====================================================================
METERS_PER_GRID_UNIT = 10       
ENERGY_PER_METER = 0.005        
ENERGY_PER_MB = 0.001           

NODE_BATTERY_DECAY_RATE = 0.5   
WIRELESS_CHG_RATE_TO_NODE = 8.5  
DRONE_ENERGY_LOSS_FOR_WPT = 2.0  

class TaskStatus(Enum):
    PENDING = 0
    ASSIGNED = 1
    PROCESSING = 2
    COMPLETED = 3
    RETURNED = 4
    OFFLOADING = 5

class UAVStatus(Enum):
    IDLE = 0
    WORKING = 1
    MOVING_TO_CHARGE = 2
    CHARGING = 3
    BEAMING_ENERGY = 4

@dataclass
class Request:
    def __init__(self, request_id: int, data_to_offload: float, priority: int, deadline: float):
        self.id = request_id
        self.data_to_offload = data_to_offload  
        self.priority = priority                
        self.deadline = deadline                
        self.status = TaskStatus.PENDING
        self.assigned_uav = None
        self.source_iot_id = None
        self.progress = 0.0                     

    def __str__(self):
        return f"[Req {self.id} | Size: {self.data_to_offload}MB | Priority: {self.priority} | Progress: {self.progress:.1f}/{self.data_to_offload}MB | Status: {self.status.name}]"

# =====================================================================
# BLOCK 3: PHYSICAL HARDWARE LAYER
# =====================================================================
class ChargingStation:
    def __init__(self, x: float, y: float, charging_rate: float):
        self.x, self.y = x, y
        self.charging_rate = charging_rate
        self.charging_radius = 150.0  

    def is_in_range(self, uav_x: float, uav_y: float) -> bool:
        dist = math.sqrt(((self.x - uav_x) * METERS_PER_GRID_UNIT)**2 + ((self.y - uav_y) * METERS_PER_GRID_UNIT)**2)
        return dist <= self.charging_radius

class IoTNode:
    def __init__(self, id: int, x: float, y: float, radius: float, initial_energy: Optional[float] = None):
        self.id = id
        self.x, self.y = x, y
        self.radius = radius            
        self.request_queue = {}
        self.ack_set = set()
        
        self.max_energy = 100.0
        self.current_energy = initial_energy if initial_energy is not None else random.uniform(25.0, 65.0)
        self.level_of_health = self.current_energy / self.max_energy
        self.is_dead = False

    def recieve_request(self, request: Request):
        request.source_iot_id = self.id
        self.request_queue[request.id] = request

    def update_physics(self, time_step: float):
        if self.is_dead: return
        self.current_energy -= NODE_BATTERY_DECAY_RATE * time_step
        if self.current_energy <= 0:
            self.current_energy = 0.0
            self.is_dead = True
        self.level_of_health = self.current_energy / self.max_energy
        
        if self.level_of_health < 0.30:
            for req in self.request_queue.values():
                if req.status in [TaskStatus.PENDING, TaskStatus.RETURNED]:
                    req.priority = 3  

class UAV:
    def __init__(self, id: int, x: float, y: float, operational_radius: float, initial_battery: Optional[float] = None):
        self.id = id
        self.x, self.y = x, y
        self.radius = operational_radius
        self.battery_level = initial_battery if initial_battery is not None else random.uniform(80.0, 100.0)
        self.max_energy = 100.0
        self.speed = 25.0              
        self.data_rate = 15.0           
        self.request_queue = {}
        self.status = UAVStatus.IDLE
        self.path = self.generate_cyclic_trajectory(x, y)
        self.current_path_index = 0
        self.is_traversing = False
        self.traverse_thread = None

    def generate_cyclic_trajectory(self, start_x, start_y) -> List[Tuple[float, float]]:
        waypoints = [(start_x, start_y)]
        for _ in range(4): # Enhanced path exploration vectors
            waypoints.append((random.randint(100, 1900), random.randint(100, 1900)))
        waypoints.append((start_x, start_y))
        return waypoints

    def start_traversing(self):
        self.is_traversing = True
        self.traverse_thread = threading.Thread(target=self.traverse, daemon=True)
        self.traverse_thread.start()

    def traverse(self):
        while self.is_traversing:
            if self.status in [UAVStatus.CHARGING, UAVStatus.MOVING_TO_CHARGE]: 
                time.sleep(0.3) 
                continue
            if self.current_path_index < len(self.path):
                old_x, old_y = self.x, self.y
                self.x, self.y = self.path[self.current_path_index]
                self.current_path_index += 1
                
                step_dist = math.sqrt(((self.x - old_x) * METERS_PER_GRID_UNIT)**2 + ((self.y - old_y) * METERS_PER_GRID_UNIT)**2)
                
                if self.status != UAVStatus.CHARGING:
                    self.battery_level -= step_dist * ENERGY_PER_METER * 0.01
                if self.battery_level < 0: self.battery_level = 0.0
                time.sleep(0.1)  
            else:
                self.current_path_index = 0

    def stop_traversing(self):
        self.is_traversing = False
        if self.traverse_thread:
            self.traverse_thread.join(timeout=1)

    def is_available(self) -> bool:
        # High load relaxation - can accept up to 3 queue components in stress scenarios
        return (len(self.request_queue) < 3 and self.status in [UAVStatus.IDLE, UAVStatus.WORKING])

# =====================================================================
# BLOCK 4: CORE ORCHESTRATION LOGIC
# =====================================================================
class UnifiedTaskManager:
    def __init__(self, weights: Tuple[float, float, float], grid_size: int):
        self.alpha, self.beta, self.gamma = weights
        self.uavs: List[UAV] = []
        self.iot_nodes: List[IoTNode] = []
        self.charging_station = ChargingStation(1000, 1000, 45.0) # Boosted ground support station
        self.enable_smart_wpt_algorithm = True  
        self.total_energy_beamed_to_nodes = 0.0
        self.completed_tasks = 0
        self.total_tasks = 0

    def calculate_real_distance(self, point1: Tuple[float, float], point2: Tuple[float, float]) -> float:
        return math.sqrt(((point2[0] - point1[0]))**2 + ((point2[1] - point1[1]))**2)

    def calculate_utility(self, uav: UAV, iot_node: IoTNode, distance: float, max_distance: float) -> float:
        energy_term = self.alpha * (uav.battery_level / 100.0)
        data_rate_term = self.beta * (uav.data_rate / 25.0)
        distance_term = self.gamma * (max_distance - distance) / max_distance
        
        node_health_incentive = 0.0
        if self.enable_smart_wpt_algorithm and iot_node.level_of_health < 0.35:
            node_health_incentive = 0.5 * (1.0 - iot_node.level_of_health) # Aggressive balancing incentive
            
        return energy_term + data_rate_term + distance_term + node_health_incentive

    def handle_charging(self):
        for uav in self.uavs:
            if uav.battery_level <= 25.0 and uav.status != UAVStatus.CHARGING:
                uav.status = UAVStatus.MOVING_TO_CHARGE
                print(f"[CRITICAL CONTROL] >> UAV Drone-{uav.id} low battery ({uav.battery_level:.1f}%). Aborting tasks -> RTB Base Station.")
                uav.x, uav.y = self.charging_station.x, self.charging_station.y
                
            if uav.status == UAVStatus.MOVING_TO_CHARGE or uav.status == UAVStatus.CHARGING:
                if self.charging_station.is_in_range(uav.x, uav.y):
                    uav.status = UAVStatus.CHARGING
                    uav.battery_level = min(100.0, uav.battery_level + self.charging_station.charging_rate)
                    print(f"[BASE-PAD-STATION] >> UAV Drone-{uav.id} in dock. Power Level: {uav.battery_level:.1f}%")
                    if uav.battery_level >= 90.0:
                        uav.status = UAVStatus.IDLE

    def handle_wireless_power_transfer(self):
        if not self.enable_smart_wpt_algorithm: return  
        for uav in self.uavs:
            if uav.battery_level > 20.0 and uav.status in [UAVStatus.IDLE, UAVStatus.WORKING, UAVStatus.CHARGING]:
                for node in self.iot_nodes:
                    if node.is_dead or node.level_of_health >= 0.80: continue
                    dist_node = self.calculate_real_distance((uav.x, uav.y), (node.x, node.y))
                    if dist_node <= node.radius:
                        prev_status = uav.status
                        if uav.status != UAVStatus.CHARGING:
                            uav.status = UAVStatus.BEAMING_ENERGY
                        
                        node.current_energy = min(80.0, node.current_energy + WIRELESS_CHG_RATE_TO_NODE)
                        uav.battery_level -= DRONE_ENERGY_LOSS_FOR_WPT
                        self.total_energy_beamed_to_nodes += WIRELESS_CHG_RATE_TO_NODE
                        
                        print(f"[⚡ WPT INTERCEPT] >> Drone-{uav.id} feeding Critical IoTNode-{node.id}. Capacity: {node.current_energy:.1f}/80.0%")
                        
                        if uav.status != UAVStatus.CHARGING:
                            uav.status = UAVStatus.IDLE
                        break  

    def handle_task_allocation_and_processing(self):
        for node in self.iot_nodes:
            if node.is_dead: continue
            tasks_to_allocate = [t for t in node.request_queue.values() if t.status == TaskStatus.PENDING]
            
            for task in tasks_to_allocate:
                responses = []
                for uav in self.uavs:
                    dist = self.calculate_real_distance((uav.x, uav.y), (node.x, node.y))
                    if dist <= node.radius and uav.battery_level > 25.0 and uav.is_available():
                        utility = self.calculate_utility(uav, node, dist, node.radius)
                        responses.append((uav, utility))
                
                if responses:
                    selected_uav = max(responses, key=lambda x: x[1])[0]
                    task.status = TaskStatus.ASSIGNED
                    task.assigned_uav = selected_uav.id
                    selected_uav.request_queue[task.id] = task
                    node.ack_set.add(task.id)

        for uav in self.uavs:
            if uav.status in [UAVStatus.CHARGING, UAVStatus.MOVING_TO_CHARGE]:
                for t_id, task in list(uav.request_queue.items()):
                    if task.status != TaskStatus.COMPLETED:
                        available_neighbors = [o for o in self.uavs if o.id != uav.id and o.is_available()]
                        if available_neighbors:
                            target_uav = available_neighbors[0]
                            task.status = TaskStatus.OFFLOADING
                            task.assigned_uav = target_uav.id
                            target_uav.request_queue[task.id] = task
                            del uav.request_queue[t_id]
                            print(f"[💥 HIGH-LOAD HANDOVER] >> Drone-{uav.id} offloaded Task-{task.id} to Drone-{target_uav.id} due to low battery tracker.")
                        else:
                            task.status = TaskStatus.PENDING
                            task.assigned_uav = None
                            del uav.request_queue[t_id]
                continue

            active_tasks = [t for t in uav.request_queue.values() if t.status in [TaskStatus.ASSIGNED, TaskStatus.PROCESSING, TaskStatus.OFFLOADING]]
            if active_tasks:
                uav.status = UAVStatus.WORKING
                current_task = active_tasks[0]
                current_task.status = TaskStatus.PROCESSING
                
                print(f"[⚙️ HEAVY PROCESSING] >> Drone-{uav.id} processing Node-{current_task.source_iot_id}'s Task-{current_task.id} -> Progress: {current_task.progress:.1f}/{current_task.data_to_offload} MB.")
                
                current_task.progress += uav.data_rate
                uav.battery_level -= (uav.data_rate * ENERGY_PER_MB)
                
                if current_task.progress >= current_task.data_to_offload:
                    current_task.progress = current_task.data_to_offload
                    current_task.status = TaskStatus.COMPLETED
                    self.completed_tasks += 1
                    uav.status = UAVStatus.IDLE
                    del uav.request_queue[current_task.id]
            else:
                if uav.status == UAVStatus.WORKING: uav.status = UAVStatus.IDLE

    def update_simulation(self):
        self.handle_charging()
        self.handle_wireless_power_transfer()
        self.handle_task_allocation_and_processing()

# =====================================================================
# BLOCK 5: HIGH LOAD SIMULATION EXECUTION HARNESS
# =====================================================================
def run_integrated_pipeline():
    print("======================================================================")
    print("  RUNNING STRESS ENVIRONMENT MODEL: SCALED HIGH-LOAD NETWORK MATRIX")
    print("======================================================================")
    
    manager = UnifiedTaskManager(weights=(0.2, 0.5, 0.3), grid_size=150)

    # Dynamic Spatial Distribution for 15 Nodes across the 2D Coordinate Grid
    for i in range(CONFIG_NODES_COUNT):
        x_coord = random.uniform(200.0, 1800.0)
        y_coord = random.uniform(200.0, 1800.0)
        init_energy = random.uniform(12.0, 30.0) if i % 3 == 0 else random.uniform(60.0, 85.0)
        manager.iot_nodes.append(IoTNode(id=i, x=x_coord, y=y_coord, radius=950.0, initial_energy=init_energy))

    # Initializing 2 Bottleneck Drones
    for j in range(CONFIG_DRONES_COUNT):
        batt_init = 22.0 if j == 0 else 98.0
        manager.uavs.append(UAV(id=j, x=1000.0, y=1000.0, operational_radius=500.0, initial_battery=batt_init))

    for drone in manager.uavs:
        drone.start_traversing()

    # Load Distribution Engine
    task_id_counter = 500
    tasks_per_node = max(1, CONFIG_TOTAL_TASKS // CONFIG_NODES_COUNT)
    for node in manager.iot_nodes:
        for _ in range(tasks_per_node):
            size_mb = float(random.randint(15, 35))  
            node.recieve_request(Request(task_id_counter, size_mb, priority=1, deadline=120.0))
            task_id_counter += 1

    manager.total_tasks = sum(len(node.request_queue) for node in manager.iot_nodes)

    for tick in range(SIMULATION_TICKS):
        print(f"\n--- [HIGH LOAD TIME FRAME TICK: {tick}/{SIMULATION_TICKS}] ---")
        print(f"[SYSTEM STATUS] >> Drones Active: {CONFIG_DRONES_COUNT} | Queue Backlog Tasks Pending: {manager.total_tasks - manager.completed_tasks}")
        
        for node in manager.iot_nodes:
            node.update_physics(time_step=1.0)
        manager.update_simulation()
        
        time.sleep(0.4) 

    for drone in manager.uavs:
        drone.stop_traversing()

    print("\n+--------------------------------------------------------------------+")
    print("|            HIGH-LOAD ANALYSIS EXECUTIVE SUMMARY OUTPUT REPORT      |")
    print("+--------------------------------------------------------------------+")
    print(f"  Network Operational State    : STRESS TEST MATRIX ACTIVE")
    print(f"  Nodes Alive (Surviving)      : {sum(1 for n in manager.iot_nodes if not n.is_dead)} / {len(manager.iot_nodes)}")
    print(f"  Cooperative Tasks Dispatched : {manager.completed_tasks} / {manager.total_tasks} Actions Executed")
    print(f"  System Efficiency Metric     : {(manager.completed_tasks / max(1, manager.total_tasks))*100:.2f}% Yield")
    print(f"  WPT Downlink Grid Delivery   : {manager.total_energy_beamed_to_nodes:.2f} Wh Transferred")
    print("+--------------------------------------------------------------------+\n")

if __name__ == "__main__":
    run_integrated_pipeline()