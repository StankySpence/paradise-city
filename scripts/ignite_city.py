#!/usr/bin/env python3
"""
Ignite City - Launch a city-wide self-improvement cycle.

Target: All major buildings.
Profile: BUILDING_SELF_AUDIT
"""

import os
import sys
import time

# Ensure path
sys.path.append(os.getcwd())

try:
    from immigration.swarm_coordinator import SwarmCoordinator
except ImportError:
    print("Error: Could not import SwarmCoordinator. Run from project root.")
    sys.exit(1)

BUILDINGS = [
    "controltower",
    "factory",
    "rnd",
    "qa",
    "immigration",
    "postal",
    "infrastructure",
    "core",
]


def main():
    print(f"IGNITING PARADISE CITY... Target: {len(BUILDINGS)} Buildings")

    coordinator = SwarmCoordinator()

    # 1. Create Tasks
    tasks = []
    for i, building in enumerate(BUILDINGS):
        # We can parallelize or sequentialize.
        # Let's do 2 waves of 4 to manage budget/load.
        wave_id = 1 if i < 4 else 2

        tasks.append(
            {
                "wave": wave_id,
                "id": f"AUDIT-{building.upper()}",
                "profile": "BUILDING_SELF_AUDIT",
                "context": {
                    "target": building,
                    "detail": "Perform full code quality, security, and documentation audit.",
                },
            }
        )

    # 2. Plan Waves
    waves = coordinator.plan_waves(tasks)
    print(f"Planned {len(waves)} Waves.")

    # 3. Execute
    for wave in waves:
        print(f"\n--- Executing {wave.name} ---")
        results = coordinator.execute_wave(wave)

        print(f"Wave {wave.id} Results:")
        for task_id, status in results.items():
            print(f"  {task_id}: {status}")

        time.sleep(1)  # Brief pause between waves

    print("\nCITY-WIDE AUDIT COMPLETE.")


if __name__ == "__main__":
    main()
