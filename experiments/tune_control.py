import argparse
import itertools
import os
import sys
import tempfile
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "sim"), str(ROOT / "control"), str(ROOT / "experiments" / "analysis")]

import sumolib
import traci
from analyze import run_metrics
from decision_service.config import Band, load_plan_ids, load_thresholds
from decision_service.policy import DecisionPolicy
from runner import JUNCTIONS, NET, ROUTES, SIGNAL_PLANS, read_junction
from signal_plans import SignalController, Split, load_signal_plans

THRESHOLDS = ROOT / "control" / "config" / "thresholds.yaml"
OUT = ROOT / "results" / "tuning"
SCENARIOS = ["s1_normal", "s2_yogun", "s3_bozulma"]
MAX_TIME = 3600
RAW_FIELD = {"avg_queue": "queue_len", "avg_wait": "waiting_time_sum", "avg_occupancy": "occupancy"}
OBJECTIVE = "mean_time_loss_s"


def simulate(task):
    scenario, seed, control, timing = task
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        traci.start([
            sumolib.checkBinary("sumo"),
            "-n", str(NET),
            "-r", str(ROUTES / f"{scenario}.rou.xml"),
            "--seed", str(seed),
            "--end", str(MAX_TIME),
            "--tripinfo-output", str(out / "tripinfo.xml"),
            "--summary-output", str(out / "summary.xml"),
            "--no-step-log", "true",
            "--no-warnings", "true",
        ])
        changes = 0
        try:
            if control is None:
                while traci.simulation.getMinExpectedNumber() > 0:
                    traci.simulationStep()
            else:
                changes = control_loop(*control, *timing)
        finally:
            traci.close()
        return {"changes": changes, **run_metrics(out)}


def control_loop(plans, thresholds, window_s, delay_s, speed):
    window, delay = window_s * speed, delay_s * speed
    controller = SignalController(plans, JUNCTIONS)
    controller.install()
    policy = DecisionPolicy(thresholds)
    field = RAW_FIELD[thresholds.metric]
    samples = {junction_id: [] for junction_id in JUNCTIONS}
    pending = []
    window_start = 0.0
    changes = 0
    while traci.simulation.getMinExpectedNumber() > 0 and traci.simulation.getTime() < MAX_TIME:
        traci.simulationStep()
        now = traci.simulation.getTime()
        for _, junction_id, plan_id in [p for p in pending if p[0] <= now]:
            if controller.current[junction_id] != plan_id:
                controller.apply(junction_id, plan_id)
                changes += 1
        pending = [p for p in pending if p[0] > now]
        for junction_id, tls_id in JUNCTIONS.items():
            samples[junction_id].append(read_junction(tls_id)[field])
        if now - window_start < window:
            continue
        for junction_id, values in samples.items():
            command = policy.handle({
                "run_id": "tuning",
                "junction_id": junction_id,
                "window_start": int(window_start / speed * 1000),
                "window_end": int(now / speed * 1000),
                "min_event_ts_ms": int(window_start / speed * 1000),
                thresholds.metric: sum(values) / len(values),
            }, now_ms=0)
            if command:
                pending.append((now + delay, junction_id, command["plan_id"]))
            values.clear()
        window_start = now
    return changes


class Evaluator:
    def __init__(self, args):
        self.args = args
        self.timing = (args.window, args.delay, args.speed)
        self.pool = Pool(args.workers)
        self.fixed = self._scenario_means([self._tasks(None)])[0]
        self.history = []

    def _tasks(self, control):
        return [(scenario, seed, control, self.timing) for scenario in self.args.scenarios for seed in self.args.seeds]

    def _scenario_means(self, task_groups):
        flat = [task for group in task_groups for task in group]
        results = iter(self.pool.map(simulate, flat))
        means = []
        for group in task_groups:
            rows = pd.DataFrame([{"scenario": task[0], **next(results)} for task in group])
            means.append(rows.groupby("scenario")[[OBJECTIVE, "mean_waiting_s", "changes"]].mean())
        return means

    def score(self, labelled_controls):
        means = self._scenario_means([self._tasks(control) for _, control in labelled_controls])
        scores = []
        for (label, _), mean in zip(labelled_controls, means):
            change = (mean[OBJECTIVE] - self.fixed[OBJECTIVE]) / self.fixed[OBJECTIVE] * 100
            row = {
                "config": label,
                **{f"{s}_change_pct": round(v, 1) for s, v in change.items()},
                "mean_change_pct": round(change.mean(), 2),
                "worst_change_pct": round(change.max(), 1),
                "changes_per_run": round(mean["changes"].mean(), 1),
            }
            self.history.append(row)
            scores.append(row)
        return scores

    def close(self):
        self.pool.close()


def with_split(plans, plan_id, junction_id, split):
    plan = plans.plans[plan_id]
    updated = replace(plan, junctions={**plan.junctions, junction_id: split})
    return replace(plans, plans={**plans.plans, plan_id: updated})


def describe_plans(plans):
    lines = []
    for plan_id, plan in plans.plans.items():
        if plan_id == plans.default_plan:
            continue
        splits = ", ".join(
            f"{j}={s.main_green_s:g}/{s.side_green_s:g}" for j, s in
            ((j, plan.split_for(j)) for j in sorted(plans.main_phase))
        )
        lines.append(f"{plan_id}: {splits}")
    return "; ".join(lines)


def search_plans(evaluator, args):
    plans = load_signal_plans(SIGNAL_PLANS)
    thresholds = load_thresholds(THRESHOLDS, load_plan_ids(SIGNAL_PLANS))
    splits = [Split(*map(float, s.split("/"))) for s in args.splits]
    best = evaluator.score([(describe_plans(plans), (plans, thresholds))])[0]
    print(f"Başlangıç: {best['mean_change_pct']:+.2f}%  {best['config']}", flush=True)
    for round_index in range(args.rounds):
        improved = False
        for plan_id in [p for p in plans.plans if p != plans.default_plan]:
            for junction_id in sorted(plans.main_phase):
                variants = [with_split(plans, plan_id, junction_id, split) for split in splits]
                scores = evaluator.score([(describe_plans(v), (v, thresholds)) for v in variants])
                index = min(range(len(scores)), key=lambda i: scores[i]["mean_change_pct"])
                if scores[index]["mean_change_pct"] < best["mean_change_pct"] - args.min_gain:
                    plans, best, improved = variants[index], scores[index], True
                print(f"Tur {round_index + 1} {plan_id}/{junction_id}: {best['mean_change_pct']:+.2f}%  "
                      f"{best['config']}", flush=True)
        if not improved:
            break
    return best


def rank(row):
    return row["mean_change_pct"], row["worst_change_pct"]


def search_thresholds(evaluator, args):
    plans = load_signal_plans(SIGNAL_PLANS)
    base = load_thresholds(THRESHOLDS, load_plan_ids(SIGNAL_PLANS))
    controls = []
    for mid, high, gap, consecutive, interval in itertools.product(
        args.mid_enter, args.high_enter, args.gap, args.consecutive, args.interval
    ):
        if mid >= high or mid - gap <= 0:
            continue
        thresholds = replace(
            base,
            mid=Band(mid, mid - gap),
            high=Band(high, high - gap),
            consecutive_windows=consecutive,
            min_control_interval_ms=int(interval * 1000),
        )
        label = f"mid={mid:g}/{mid - gap:g} high={high:g}/{high - gap:g} n={consecutive} interval={interval:g}s"
        controls.append((label, (plans, thresholds)))
    print(f"{len(controls)} eşik adayı değerlendiriliyor", flush=True)
    best = None
    batches = [controls[i:i + args.batch] for i in range(0, len(controls), args.batch)]
    for index, batch in enumerate(batches, start=1):
        candidate = min(evaluator.score(batch), key=rank)
        best = candidate if best is None or rank(candidate) < rank(best) else best
        print(f"Grup {index}/{len(batches)}: {best['mean_change_pct']:+.2f}%  {best['config']}", flush=True)
    return best


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["plans", "thresholds"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[4, 5, 6])
    parser.add_argument("--scenarios", nargs="+", choices=SCENARIOS, default=SCENARIOS)
    parser.add_argument("--splits", nargs="+", default=["39/39", "45/33", "50/28", "54/24", "33/45", "28/50", "24/54"])
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--min-gain", type=float, default=0.3)
    parser.add_argument("--mid-enter", nargs="+", type=float, default=[3, 4, 6, 8])
    parser.add_argument("--high-enter", nargs="+", type=float, default=[8, 10, 12, 14])
    parser.add_argument("--gap", nargs="+", type=float, default=[2, 3])
    parser.add_argument("--consecutive", nargs="+", type=int, default=[2, 3])
    parser.add_argument("--interval", nargs="+", type=float, default=[60])
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--speed", type=float, default=2.0)
    parser.add_argument("--window", type=float, default=float(os.getenv("WINDOW_SECONDS", "10")))
    parser.add_argument("--delay", type=float, default=8.0)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = parser.parse_args()

    evaluator = Evaluator(args)
    try:
        best = search_plans(evaluator, args) if args.stage == "plans" else search_thresholds(evaluator, args)
    finally:
        evaluator.close()

    OUT.mkdir(parents=True, exist_ok=True)
    history = pd.DataFrame(evaluator.history).sort_values(["mean_change_pct", "worst_change_pct"])
    history.to_csv(OUT / f"{args.stage}.csv", index=False)
    with pd.option_context("display.width", 220, "display.max_columns", 20, "display.max_colwidth", 90):
        print(f"\n{OBJECTIVE} için sabit zamanlıya göre % değişim (negatif = daha iyi), seed {args.seeds}:")
        print(history.head(10).to_string(index=False))
    print(f"\nEn iyi: {best['config']} ({best['mean_change_pct']:+.2f}%)")
    print(f"Tüm sonuçlar: {OUT / f'{args.stage}.csv'}")


if __name__ == "__main__":
    main()
