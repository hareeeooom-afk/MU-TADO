
import random
import time
import math
from enum import Enum
from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict

# =====================================================================
# TIME CONTROL & THROUGHPUT PACE TUNING
# =====================================================================
FRAME_CLOCK_DELAY_SEC = 0.1      # <-- THE COMMAND CONTROL VARIABLE (Pacing delay between ticks in seconds)
                                  # Set to 0.05 for high-speed automated benchmarking execution.
                                  # Increase to 0.5 or 1.0 if you want to inspect frames slowly.

# =====================================================================
# #NODES AND UAVS MODIFICATIONS 
# DEPENDING ON THE NEEDS REQUIRED MODIFICATIONS CAN BE IMPLEMENTED
# =====================================================================
METERS_PER_GRID_UNIT = 10.0       
ENERGY_PER_METER = 0.005          
ENERGY_PER_MB = 0.0005            # Optimized energy cost per MB to match higher data throughput rates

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

# =====================================================================
# PHYSICAL HARDWARE LAYER
# =====================================================================
class ChargingStation:
    def __init__(self, station_id: int, x: float, y: float, charging_rate: float):
        self.id = station_id
        self.x = x
        self.y = y
        self.charging_rate = charging_rate
        self.charging_radius = 2500.0  

    def is_in_range(self, uav_x: float, uav_y: float) -> bool:
        dist = math.sqrt(((self.x - uav_x) * METERS_PER_GRID_UNIT)**2 + 
                         ((self.y - uav_y) * METERS_PER_GRID_UNIT)**2)
        return dist <= self.charging_radius

class IoTNode:
    def __init__(self, node_id: int, x: float, y: float, radius: float, initial_energy: float):
        self.id = node_id
        self.x = x
        self.y = y
        self.radius = radius  
        self.request_queue: Dict[int, Request] = {}
        self.max_energy = 100.0
        
        # #RECHARGING OF DEVICES RANDOMLY 
        # IN ORDER TO MAINTAIN STABILITY OF OPERATIONS
        self.current_energy = initial_energy
        self.level_of_health = self.current_energy / self.max_energy
        self.is_dead = False

    def receive_request(self, request: Request):
        self.request_queue[request.id] = request

    def update_physics(self, time_step: float):
        # #health level of node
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
    def __init__(self, uav_id: int, x: float, y: float, operational_radius: float, initial_battery: float):
        self.id = uav_id
        self.x = x
        self.y = y
        self.radius = operational_radius
        self.battery_level = initial_battery
        self.max_energy = 100.0
        self.speed = 50.0               
        
        # HIGH-SPEED TUNING: Raised from 45.0 to 95.0 MB/tick for timely pipeline execution
        self.data_rate = 95.0           
        
        self.request_queue: Dict[int, Request] = {}
        self.status = UAVStatus.IDLE
        self.path = self.generate_cyclic_trajectory(x, y)
        self.current_path_index = 0

    def generate_cyclic_trajectory(self, start_x: float, start_y: float) -> List[Tuple[float, float]]:
        waypoints = [(start_x, start_y)]
        for _ in range(4):
            waypoints.append((random.uniform(100.0, 1900.0), random.uniform(100.0, 1900.0)))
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
                
            step_dist_meters = math.sqrt(((self.x - old_x) * METERS_PER_GRID_UNIT)**2 + 
                                         ((self.y - old_y) * METERS_PER_GRID_UNIT)**2)
            
            self.battery_level -= step_dist_meters * ENERGY_PER_METER
            if self.battery_level < 0: 
                self.battery_level = 0.0
                
            return f"[NAV] UAV-{self.id} -> ({self.x:.1f}, {self.y:.1f}) | Batt: {self.battery_level:.1f}%"
        else:
            self.current_path_index = 0
            return None

    def is_available(self) -> bool:
        return len(self.request_queue) < 6 and self.status in [UAVStatus.IDLE, UAVStatus.WORKING]

# =====================================================================
# CORE SIMULATION ORCHESTRATOR
# =====================================================================
class UnifiedTaskManager:
    def __init__(self, weights: Tuple[float, float, float]):
        self.alpha, self.beta, self.gamma = weights
        self.uavs: List[UAV] = []
        self.iot_nodes: List[IoTNode] = []
        
        # #MULTIPLE CHARGING STATION
        # TO INCREASE GROUND SUPPORT
        self.charging_stations = [
            ChargingStation(station_id=1, x=500.0, y=500.0, charging_rate=35.0),
            ChargingStation(station_id=2, x=1500.0, y=1500.0, charging_rate=45.0)
        ]
        self.total_energy_beamed_to_nodes = 0.0
        self.completed_tasks = 0
        self.total_tasks = 0
        self.frame_logs: List[str] = []

    def calculate_real_distance(self, p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        return math.sqrt(((p2[0] - p1[0]) * METERS_PER_GRID_UNIT)**2 + 
                         ((p2[1] - p1[1]) * METERS_PER_GRID_UNIT)**2)

    def calculate_utility(self, uav: UAV, iot_node: IoTNode, distance: float, max_range: float) -> float:
        energy_term = self.alpha * (uav.battery_level / 100.0)
        data_rate_term = self.beta * (uav.data_rate / 95.0)
        distance_term = self.gamma * (max_range - distance) / max_range if max_range > 0 else 0
        
        node_health_incentive = 0.0
        if iot_node.level_of_health < 0.35:
            node_health_incentive = 0.5 * (1.0 - iot_node.level_of_health)
            
        return energy_term + data_rate_term + distance_term + node_health_incentive

    def handle_charging(self):
        # #DRONE/UAV charging
        for uav in self.uavs:
            if uav.battery_level <= 25.0 and uav.status != UAVStatus.CHARGING:
                uav.status = UAVStatus.MOVING_TO_CHARGE
                nearest_station = min(self.charging_stations, key=lambda cs: math.hypot(uav.x - cs.x, uav.y - cs.y))
                uav.x, uav.y = nearest_station.x, nearest_station.y
                self.frame_logs.append(f"[CHARGE-ROUTE] UAV-{uav.id} routing to Station-{nearest_station.id} (Low Battery)")
                
            if uav.status in [UAVStatus.MOVING_TO_CHARGE, UAVStatus.CHARGING]:
                for station in self.charging_stations:
                    if station.is_in_range(uav.x, uav.y):
                        uav.status = UAVStatus.CHARGING
                        uav.battery_level = min(100.0, uav.battery_level + station.charging_rate)
                        self.frame_logs.append(f"[DOCK-STATION-{station.id}] UAV-{uav.id} charging -> Batt: {uav.battery_level:.1f}%")
                        if uav.battery_level >= 98.0:
                            uav.status = UAVStatus.IDLE
                            self.frame_logs.append(f"[CHARGE-COMPLETE] UAV-{uav.id} fully replenished. Returning to wing operations.")
                        break

    def handle_wireless_power_transfer(self):
        # #charging of nodes
        for uav in self.uavs:
            # #UAV IDLE CHARGING
            if uav.battery_level > 30.0 and uav.status in [UAVStatus.IDLE, UAVStatus.WORKING]:
                for node in self.iot_nodes:
                    if node.is_dead or node.level_of_health >= 0.85: 
                        continue
                    
                    dist_meters = self.calculate_real_distance((uav.x, uav.y), (node.x, node.y))
                    if dist_meters <= node.radius:
                        uav.status = UAVStatus.BEAMING_ENERGY
                        
                        # #idle nodes charging
                        node.current_energy = min(90.0, node.current_energy + WIRELESS_CHG_RATE_TO_NODE)
                        uav.battery_level -= DRONE_ENERGY_LOSS_FOR_WPT
                        self.total_energy_beamed_to_nodes += WIRELESS_CHG_RATE_TO_NODE
                        self.frame_logs.append(f"[WPT INTERCEPT] UAV-{uav.id} beaming energy to Node-{node.id}. Node Energy: {node.current_energy:.1f}%")
                        uav.status = UAVStatus.IDLE
                        break  

    def handle_task_allocation_and_processing(self):
        # =================================================================================
        # CONCEPT-2 IMPL: "SELECTION OF DRONES BY NODES AND THEIR RESPONSE SIMULTANEOUSLY"# #messaging
        # =================================================================================
        for node in self.iot_nodes:
            if node.is_dead: 
                continue
            
            pending_tasks = [t for t in node.request_queue.values() if t.status == TaskStatus.PENDING]
            for task in pending_tasks:
                best_uav = None
                max_utility = -float('inf')
                suitable_drones_count = 0
                
                # "HERE EVERY NODES SENDS MESSAGE TO EVERY DRONES" -> Broadcast Phase
                self.frame_logs.append(f"[CONCEPT-2 BROADCAST] Node-{node.id} broadcasting Request-{task.id} to ALL Drones...") # messaging
                
                for uav in self.uavs:
                    # "BUT ONLY SUITABLE DRONE SHOULD REPLY"
                    if uav.battery_level > 30.0 and uav.is_available():
                        dist_meters = self.calculate_real_distance((uav.x, uav.y), (node.x, node.y))
                        if dist_meters <= node.radius:
                            suitable_drones_count += 1
                            utility = self.calculate_utility(uav, node, dist_meters, node.radius)
                            if utility > max_utility:
                                max_utility = utility
                                best_uav = uav
                
                # "SUITABLE DRONE REPLIES TO SUITABLE NODE"
                if best_uav:
                    self.frame_logs.append(f"[CONCEPT-2 REPLY] {suitable_drones_count} suitable drones found in range. UAV-{best_uav.id} (Batt: {best_uav.battery_level:.1f}%) connected to Node-{node.id}.") # messaging
                    
                    task.status = TaskStatus.ASSIGNED
                    task.assigned_uav = best_uav.id # messaging
                    best_uav.request_queue[task.id] = task # messaging
                    self.frame_logs.append(f"[TRANSMISSION-UP] Node-{node.id} >> Transmitting Data ({task.data_to_offload}MB) >> UAV-{best_uav.id}") # messaging

        for uav in self.uavs:
            if uav.status in [UAVStatus.CHARGING, UAVStatus.MOVING_TO_CHARGE]:
                for t_id, task in list(uav.request_queue.items()):
                    if task.status != TaskStatus.COMPLETED:
                        neighbors = [o for o in self.uavs if o.id != uav.id and o.is_available() and o.battery_level > 40.0]
                        if neighbors:
                            target_uav = neighbors[0]
                            task.status = TaskStatus.OFFLOADING
                            task.assigned_uav = target_uav.id
                            target_uav.request_queue[task.id] = task # messaging
                            self.frame_logs.append(f"[DRONE-TO-DRONE OFFLOAD] UAV-{uav.id} (Low Battery) >> Handing over Task-{task.id} >> UAV-{target_uav.id}") # messaging
                            del uav.request_queue[t_id]
                        else:
                            task.status = TaskStatus.PENDING
                            task.assigned_uav = None
                            del uav.request_queue[t_id]
                continue

            # #offloading / processing step
            active_tasks = [t for t in uav.request_queue.values() if t.status in [TaskStatus.ASSIGNED, TaskStatus.PROCESSING, TaskStatus.OFFLOADING]]
            if active_tasks:
                uav.status = UAVStatus.WORKING
                current_task = active_tasks[0]
                current_task.status = TaskStatus.PROCESSING
                
                processing_step = min(uav.data_rate, current_task.data_to_offload - current_task.progress)
                current_task.progress += processing_step
                uav.battery_level -= (processing_step * ENERGY_PER_MB)
                
                if current_task.progress >= current_task.data_to_offload:
                    current_task.status = TaskStatus.COMPLETED
                    self.completed_tasks += 1
                    uav.status = UAVStatus.IDLE
                    
                    source_node = self.iot_nodes[current_task.source_iot_id]
                    if current_task.id in source_node.request_queue:
                        source_node.request_queue[current_task.id].status = TaskStatus.COMPLETED # messaging
                        
                    self.frame_logs.append(f"[TRANSMISSION-DOWN] UAV-{uav.id} >> Returning Processed Task-{current_task.id} Result >> Node-{source_node.id}") # messaging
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
# SYSTEM TESTING HARNESS RUNNER
# =====================================================================
def execute_benchmark_profile(uav_count: int, node_count: int, task_count: int, ticks: int):
    manager = UnifiedTaskManager(weights=(0.35, 0.45, 0.20))
    
    for i in range(node_count): #area/range
        x_pos = random.uniform(100.0, 1900.0)
        y_pos = random.uniform(100.0, 1900.0)
        init_energy = random.uniform(35.0, 90.0)
        manager.iot_nodes.append(IoTNode(node_id=i, x=x_pos, y=y_pos, radius=8500.0, initial_energy=init_energy))

    for j in range(uav_count):
        uav_x = random.uniform(300.0, 1700.0)
        uav_y = random.uniform(300.0, 1700.0)
        init_batt = random.uniform(60.0, 100.0)
        manager.uavs.append(UAV(uav_id=j, x=uav_x, y=uav_y, operational_radius=8500.0, initial_battery=init_batt))

    # =====================================================================
    # TERMINAL UI: DRONE FLEET TO SENSOR NODE MAPPINGS
    # =====================================================================
    print(f"\n" + "-" * 110)
    print(f"📡 [TOPOLOGY MAP] Fleet: {uav_count} Drones | Ground Nodes: {node_count} | Assigned Operations: {task_count}")
    print("-" * 110)
    
    # Showing how each particular drone accesses the particular nodes
    for uav in manager.uavs[:6]: # Show a sample of the drones working
        in_range_nodes = []
        for node in manager.iot_nodes:
            dist = manager.calculate_real_distance((uav.x, uav.y), (node.x, node.y))
            if dist <= node.radius:
                in_range_nodes.append(f"Node-{node.id}")
        
        node_display = ", ".join(in_range_nodes[:5])
        if len(in_range_nodes) > 5:
            node_display += f" ... (+{len(in_range_nodes)-5} more nodes)"
            
        print(f" 🚁 DRONE [{uav.id:02d}] at ({uav.x:.0f}, {uav.y:.0f}) | Monitoring Network Sectors: [{node_display}]")
        
    if uav_count > 6:
        print(f" ... [{uav_count - 6} additional drones dispersed across the grid covering remaining node clusters] ...")
    print("-" * 110)

    task_id = 5000
    for _ in range(task_count):
        associated_node = random.choice(manager.iot_nodes)
        size_mb = float(random.randint(10, 50))
        cycles_mc = size_mb * random.uniform(1.0, 2.0) 
        deadline = random.uniform(50.0, 150.0)
        
        req = Request(id=task_id, data_to_offload=size_mb, cpu_cycles_needed=cycles_mc, 
                      priority=1, deadline=deadline, source_iot_id=associated_node.id)
        associated_node.receive_request(req)
        task_id += 1

    manager.total_tasks = task_count

    # Execution Loop with structural Pacing Delay controls
    for tick in range(ticks):
        manager.step_simulation_frame()
        
        alive_nodes_count = sum(1 for n in manager.iot_nodes if not n.is_dead)
        inactive_nodes_count = node_count - alive_nodes_count
        current_yield = (manager.completed_tasks / max(1, task_count)) * 100
        
        if tick % max(1, ticks // 4) == 0 or tick == ticks - 1:
            print(f"  ⏳ [TICK {tick:03d}] Active Nodes: {alive_nodes_count} | Inactive: {inactive_nodes_count} | Processed: {manager.completed_tasks}/{task_count} | Output: {current_yield:.1f}%")
            if manager.frame_logs:
                for log in manager.frame_logs: 
                    print(f"      ↳ {log}")
                    
        time.sleep(FRAME_CLOCK_DELAY_SEC)

    final_yield = (manager.completed_tasks / max(1, task_count)) * 100
    return alive_nodes_count, manager.completed_tasks, final_yield


def run_progressive_pipelines():
    print("\n" + "█"*110)
    print("  STARTING MU-TADO ENGINE: DYNAMIC FLEET SCALING SIMULATION ".center(110, "█"))
    print("█"*110)
    
    # =================================================================================
    # DYNAMIC PROGRESSION LOOP (Drones and Nodes are increasing simultaneously)
    # =================================================================================
    drones_progression = [10, 20, 30, 40, 50, 60]
    nodes_progression = [100, 150, 200, 300, 350, 400]
    
    # Matching them step-by-step to show scale testing
    scenarios = []
    for d, n in zip(drones_progression, nodes_progression):
        tasks = n * 2  # Adjusting tasks proportionally so it doesn't flood the terminal
        ticks = 500    # Optimal ticks for visual inspection per phase
        scenarios.append((d, n, tasks, ticks))
        
    summary_results = []
    
    for idx, (uavs, nodes, tasks, ticks) in enumerate(scenarios, 1):
        # ---------------------------------------------------------
        # TERMINAL UI: TEXTUAL APPEARANCE FOR EACH PHASE
        # ---------------------------------------------------------
        print("\n\n" + "░"*110)
        print(f"  PHASE {idx} | SCALING UP >> DEPLOYING {uavs} DRONES TO MANAGE {nodes} NODES ".center(110, " "))
        print("░"*110)
        time.sleep(1) # Small aesthetic pause for terminal vibe
        
        alive_n, completed_t, final_y = execute_benchmark_profile(uavs, nodes, tasks, ticks)
        summary_results.append((uavs, nodes, tasks, alive_n, completed_t, final_y))
        
    print("\n\n" + "=" * 110)
    print("  FINAL BENCHMARK SUMMARY REPORT ".center(110, "="))
    print("=" * 110)
    print(f"| {'UAV Fleet (Drones)':<20} | {'Sensor Cluster Nodes':<22} | {'Operations Pool':<17} | {'Nodes Maintained':<18} | {'Yield Rate':<11} |")
    print("-" * 110)
    for res in summary_results:
        print(f"| {res[0]:<20} | {res[1]:<22} | {res[2]:<17} | {res[3]:<13}/{res[1]:<4} | {res[5]:>10.2f}% |")
    print("=" * 110 + "\n")

if __name__ == "__main__":
    run_progressive_pipelines()

