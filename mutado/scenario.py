import random

from .engine import UAV, IoTNode, Request, UnifiedTaskManager


def build(uav_count, node_count, task_count):
    """Create the original randomized fleet and workload."""
    manager = UnifiedTaskManager(weights=(0.35, 0.45, 0.20))

    for i in range(node_count):
        manager.iot_nodes.append(
            IoTNode(
                node_id=i,
                x=random.uniform(100.0, 1900.0),
                y=random.uniform(100.0, 1900.0),
                radius=8500.0,
                initial_energy=random.uniform(35.0, 90.0),
            )
        )

    for j in range(uav_count):
        manager.uavs.append(
            UAV(
                uav_id=j,
                x=random.uniform(300.0, 1700.0),
                y=random.uniform(300.0, 1700.0),
                operational_radius=8500.0,
                initial_battery=random.uniform(60.0, 100.0),
            )
        )

    task_id = 5000
    for _ in range(task_count):
        associated_node = random.choice(manager.iot_nodes)
        size_mb = float(random.randint(10, 50))
        req = Request(
            id=task_id,
            data_to_offload=size_mb,
            cpu_cycles_needed=size_mb * random.uniform(1.0, 2.0),
            priority=1,
            deadline=random.uniform(50.0, 150.0),
            source_iot_id=associated_node.id,
        )
        associated_node.receive_request(req)
        task_id += 1

    manager.total_tasks = task_count

    return manager
