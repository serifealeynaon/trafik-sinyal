import uuid
from dataclasses import dataclass

from .config import LEVELS

RANK = {level: rank for rank, level in enumerate(LEVELS)}
REQUIRED_FIELDS = ("run_id", "junction_id", "window_start", "window_end", "min_event_ts_ms")


@dataclass
class JunctionState:
    level: str
    direction: int = 0
    streak: int = 0
    last_window_end: int | None = None
    last_change_at: int | None = None

    def reset_streak(self):
        self.direction = 0
        self.streak = 0


class DecisionPolicy:
    def __init__(self, thresholds):
        self.t = thresholds
        self.states = {}

    def classify(self, value, current):
        t = self.t
        if current == "HIGH" and value >= t.high.exit:
            return "HIGH"
        if value >= t.high.enter:
            return "HIGH"
        if current in ("MID", "HIGH") and value >= t.mid.exit:
            return "MID"
        if value >= t.mid.enter:
            return "MID"
        return "LOW"

    def handle(self, indicator, now_ms):
        missing = [name for name in (*REQUIRED_FIELDS, self.t.metric) if indicator.get(name) is None]
        if missing:
            raise ValueError(f"eksik alanlar: {missing}")

        key = (indicator["run_id"], indicator["junction_id"])
        state = self.states.setdefault(key, JunctionState(self.t.initial_level))
        window_start, window_end = int(indicator["window_start"]), int(indicator["window_end"])
        if state.last_window_end is not None:
            if window_end <= state.last_window_end:
                return None
            if window_start != state.last_window_end:
                state.reset_streak()
        state.last_window_end = window_end

        value = float(indicator[self.t.metric])
        target = self.classify(value, state.level)
        direction = (RANK[target] > RANK[state.level]) - (RANK[target] < RANK[state.level])
        if direction == 0:
            state.reset_streak()
            return None

        state.streak = state.streak + 1 if direction == state.direction else 1
        state.direction = direction
        if state.streak < self.t.consecutive_windows:
            return None
        if state.last_change_at is not None and window_end - state.last_change_at < self.t.min_control_interval_ms:
            return None

        command = {
            "command_id": str(uuid.uuid4()),
            "run_id": indicator["run_id"],
            "junction_id": indicator["junction_id"],
            "plan_id": self.t.level_plans[target],
            "level": target,
            "reason": self._reason(state.level, target, value),
            "source_window_end": window_end,
            "source_event_ts_ms": int(indicator["min_event_ts_ms"]),
            "decision_ts_ms": now_ms,
        }
        state.level = target
        state.last_change_at = window_end
        state.reset_streak()
        return command

    def _reason(self, previous, target, value):
        t = self.t
        if RANK[target] > RANK[previous]:
            operator, limit = ">=", t.high.enter if target == "HIGH" else t.mid.enter
        else:
            operator, limit = "<", t.mid.exit if target == "LOW" else t.high.exit
        return f"{t.metric}{operator}{limit:g} for {t.consecutive_windows} windows (last={value:.2f})"
