"""Adım 1: SUMO + TraCI çalışıyor mu? Önce make_toy.py çalıştırılmış olmalı."""
import os
from pathlib import Path

import sumolib
import traci

TOY = Path(__file__).resolve().parents[2] / "sim" / "output" / "toy"
STEPS = 120
PRINT_EVERY = 20


def main():
    sumo_binary = sumolib.checkBinary(os.getenv("SUMO_BINARY", "sumo"))  # sumo veya sumo-gui
    traci.start([
        sumo_binary,
        "-n", str(TOY / "toy.net.xml"),
        "-r", str(TOY / "toy.rou.xml"),
        "--seed", "1",
        "--no-step-log", "true",
    ])

    tls_ids = traci.trafficlight.getIDList()
    print(f"Sinyalize kavşak sayısı: {len(tls_ids)} -> {list(tls_ids)}")
    tls = tls_ids[0]
    lanes = sorted(set(traci.trafficlight.getControlledLanes(tls)))  # kavşağa gelen şeritler

    for step in range(STEPS):
        traci.simulationStep()
        if step % PRINT_EVERY == 0:
            queue_len = sum(traci.lane.getLastStepHaltingNumber(l) for l in lanes)
            vehicle_count = sum(traci.lane.getLastStepVehicleNumber(l) for l in lanes)
            speeds = [traci.lane.getLastStepMeanSpeed(l) for l in lanes]
            mean_speed = sum(speeds) / len(speeds)
            waiting = sum(traci.lane.getWaitingTime(l) for l in lanes)
            occupancy = 100 * sum(traci.lane.getLastStepOccupancy(l) for l in lanes) / len(lanes)
            print(
                f"sim_time={traci.simulation.getTime():6.1f}  junction_id={tls}  "
                f"queue_len={queue_len}  vehicle_count={vehicle_count}  "
                f"mean_speed={mean_speed:.2f}  waiting_time_sum={waiting:.1f}  "
                f"occupancy={occupancy:.1f}  current_phase={traci.trafficlight.getPhase(tls)}"
            )
    traci.close()
    print("Tamam: SUMO + TraCI çalışıyor.")


if __name__ == "__main__":
    main()