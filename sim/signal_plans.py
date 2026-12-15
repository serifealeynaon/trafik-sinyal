from dataclasses import dataclass
from pathlib import Path

import traci
import yaml

PHASE_COUNT = 4


@dataclass(frozen=True)
class Split:
    main_green_s: float
    side_green_s: float


@dataclass(frozen=True)
class Plan:
    plan_id: str
    split: Split
    junctions: dict

    def split_for(self, junction_id):
        return self.junctions.get(junction_id, self.split)


@dataclass(frozen=True)
class SignalPlans:
    default_plan: str
    yellow_s: float
    plans: dict
    main_phase: dict

    def durations(self, plan_id, junction_id):
        split = self.plans[plan_id].split_for(junction_id)
        main = self.main_phase[junction_id]
        durations = [self.yellow_s] * PHASE_COUNT
        durations[main] = split.main_green_s
        durations[(main + 2) % PHASE_COUNT] = split.side_green_s
        return durations


def parse_split(spec):
    return Split(float(spec["main_green_s"]), float(spec["side_green_s"]))


def load_signal_plans(path):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    plans = {
        str(plan_id): Plan(
            str(plan_id),
            parse_split(spec),
            {str(j): parse_split(s) for j, s in (spec.get("junctions") or {}).items()},
        )
        for plan_id, spec in data["plans"].items()
    }
    main_phase = {str(junction_id): int(index) for junction_id, index in data["main_phase"].items()}
    default_plan = str(data["default_plan"])
    if default_plan not in plans:
        raise ValueError(f"default_plan '{default_plan}' plans içinde tanımlı değil")
    invalid = {junction_id: index for junction_id, index in main_phase.items() if index not in (0, 2)}
    if invalid:
        raise ValueError(f"main_phase yalnızca 0 veya 2 olabilir: {invalid}")
    unknown = sorted({j for plan in plans.values() for j in plan.junctions} - set(main_phase))
    if unknown:
        raise ValueError(f"main_phase içinde olmayan kavşak için plan tanımı: {unknown}")
    return SignalPlans(default_plan, float(data["yellow_s"]), plans, main_phase)


class SignalController:
    def __init__(self, plans, junctions):
        missing = sorted(set(junctions) - set(plans.main_phase))
        if missing:
            raise ValueError(f"main_phase tanımı eksik kavşaklar: {missing}")
        self.plans = plans
        self.junctions = junctions
        self.current = {junction_id: plans.default_plan for junction_id in junctions}

    def install(self):
        for junction_id, tls_id in self.junctions.items():
            states = self._phase_states(tls_id)
            for plan_id in self.plans.plans:
                durations = self.plans.durations(plan_id, junction_id)
                phases = [traci.trafficlight.Phase(d, s) for d, s in zip(durations, states)]
                traci.trafficlight.setProgramLogic(tls_id, traci.trafficlight.Logic(plan_id, 0, 0, phases))
            traci.trafficlight.setProgram(tls_id, self.plans.default_plan)

    def accepts(self, junction_id, plan_id):
        return junction_id in self.junctions and plan_id in self.plans.plans

    def apply(self, junction_id, plan_id):
        tls_id = self.junctions[junction_id]
        phase = traci.trafficlight.getPhase(tls_id)
        now = traci.simulation.getTime()
        spent = traci.trafficlight.getPhaseDuration(tls_id) - (traci.trafficlight.getNextSwitch(tls_id) - now)
        traci.trafficlight.setProgram(tls_id, plan_id)
        traci.trafficlight.setPhase(tls_id, phase)
        remaining = self.plans.durations(plan_id, junction_id)[phase] - spent
        traci.trafficlight.setPhaseDuration(tls_id, max(remaining, 1.0))
        self.current[junction_id] = plan_id

    @staticmethod
    def _phase_states(tls_id):
        program = traci.trafficlight.getProgram(tls_id)
        logic = next(l for l in traci.trafficlight.getAllProgramLogics(tls_id) if l.programID == program)
        states = [phase.state for phase in logic.phases]
        if len(states) != PHASE_COUNT:
            raise ValueError(f"{tls_id}: {PHASE_COUNT} fazlı program bekleniyordu, {len(states)} faz bulundu")
        return states
