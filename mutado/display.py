"""Terminal grid and battery indicators."""


def render(manager, current_tick, total_ticks):
    grid_width, grid_height = 60, 15
    grid = [[" . " for _ in range(grid_width)] for _ in range(grid_height)]

    def map_coords(x, y):
        col = min(grid_width - 1, max(0, int((x / 2000.0) * grid_width)))
        row = min(grid_height - 1, max(0, int((y / 2000.0) * grid_height)))
        return row, col

    for node in manager.iot_nodes:
        r, c = map_coords(node.x, node.y)
        grid[r][c] = " N "

    for station in manager.charging_stations:
        r, c = map_coords(station.x, station.y)
        grid[r][c] = " 🔋"

    for uav in manager.uavs:
        r, c = map_coords(uav.x, uav.y)
        grid[r][c] = " 🚁"

    print(
        "\n======================================================================================"
    )
    print("  LIVE CONSOLE MATRIX VISUALIZATION HUB  |  SCENARIO PROFILE: [FLEET_OPS]")
    print(
        "======================================================================================"
    )
    print(f"⏱️ SIMULATION TIME STEP CLOCK TICK: [{current_tick} / {total_ticks}]")

    print("┌" + "─" * (grid_width * 3) + "┐")
    for row in grid:
        print("│" + "".join(row) + "│")
    print("└" + "─" * (grid_width * 3) + "┘")
    print(
        "Map Key ->  🔋: Ground Station |  N : IoT Sensor Node | 🚁: Mobile UAV Drone\n"
    )

    def create_bar(percentage, length=15):
        filled = int((percentage / 100.0) * length)
        return "█" * filled + "░" * (length - filled)

    print("📡 --- [GROUND LEVEL SENSORS STATUS (IoT Nodes Cluster)] ---")
    for node in manager.iot_nodes[:3]:
        bar = create_bar(node.level_of_health * 100)
        status = "ONLINE " if not node.is_dead else "OFFLINE"
        print(
            f" Node ID: {node.id:<2} | Position: ({node.x:4.0f},{node.y:4.0f}) | Capacity: [{bar}] {node.level_of_health * 100:5.1f}% | Status: {status}"
        )
    if len(manager.iot_nodes) > 3:
        print(
            f" ... (+ {len(manager.iot_nodes) - 3} more nodes tracking implicitly) ..."
        )

    print("\n🚁 --- [AERIAL TELEMETRY MATRIX (UAV Drones Fleet Monitor)] ---")
    for uav in manager.uavs[:4]:
        bar = create_bar(uav.battery_level)
        print(
            f" UAV Drone ID: {uav.id:<2} | Coordinates: ({uav.x:4.0f},{uav.y:4.0f}) | Fuel Core: [{bar}] {uav.battery_level:5.1f}% | Action: {uav.status.name}"
        )
    if len(manager.uavs) > 4:
        print(f" ... (+ {len(manager.uavs) - 4} more drones operating in sector) ...")
    print(
        "======================================================================================\n"
    )
