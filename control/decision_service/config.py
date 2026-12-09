from dataclasses import dataclass
from pathlib import Path

import yaml

LEVELS = ("LOW", "MID", "HIGH")
METRICS = ("avg_queue", "avg_wait", "avg_occupancy")


@dataclass(frozen=True)
class Band:
    enter: float
    exit: float


@dataclass(frozen=True)
class Thresholds:
    metric: str
    initial_level: str
    consecutive_windows: int
    min_control_interval_ms: int
    mid: Band
    high: Band
    level_plans: dict


def load_plan_ids(path):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return {str(plan_id) for plan_id in data["plans"]}


def load_thresholds(path, plan_ids):
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    levels = data["levels"]
    thresholds = Thresholds(
        metric=data["metric"],
        initial_level=data["initial_level"],
        consecutive_windows=int(data["consecutive_windows"]),
        min_control_interval_ms=int(float(data["min_control_interval_s"]) * 1000),
        mid=Band(float(levels["MID"]["enter"]), float(levels["MID"]["exit"])),
        high=Band(float(levels["HIGH"]["enter"]), float(levels["HIGH"]["exit"])),
        level_plans={str(level): str(plan_id) for level, plan_id in data["level_plans"].items()},
    )
    validate(thresholds, plan_ids)
    return thresholds


def validate(t, plan_ids):
    errors = []
    if t.metric not in METRICS:
        errors.append(f"metric {METRICS} değerlerinden biri olmalı")
    if t.initial_level not in LEVELS:
        errors.append(f"initial_level {LEVELS} değerlerinden biri olmalı")
    if set(t.level_plans) != set(LEVELS):
        errors.append(f"level_plans tüm seviyeleri içermeli: {LEVELS}")
    unknown = sorted(set(t.level_plans.values()) - set(plan_ids))
    if unknown:
        errors.append(f"signal_plans.yaml içinde olmayan planlar: {unknown}")
    if not t.mid.exit < t.mid.enter:
        errors.append("MID için exit < enter olmalı")
    if not t.high.exit < t.high.enter:
        errors.append("HIGH için exit < enter olmalı")
    if not (t.mid.enter < t.high.enter and t.mid.exit < t.high.exit):
        errors.append("HIGH eşikleri MID eşiklerinden büyük olmalı")
    if t.consecutive_windows < 1:
        errors.append("consecutive_windows en az 1 olmalı")
    if t.min_control_interval_ms < 0:
        errors.append("min_control_interval_s negatif olamaz")
    if errors:
        raise ValueError("; ".join(errors))
