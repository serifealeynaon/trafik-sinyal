from pathlib import Path

import pytest

from decision_service.config import Band, Thresholds, load_plan_ids, load_thresholds, validate
from decision_service.policy import DecisionPolicy

ROOT = Path(__file__).resolve().parents[2]
WINDOW_MS = 10_000
T0 = 1_796_551_200_000


@pytest.fixture
def thresholds():
    return Thresholds(
        metric="avg_queue",
        initial_level="LOW",
        consecutive_windows=3,
        min_control_interval_ms=60_000,
        mid=Band(enter=6, exit=4),
        high=Band(enter=10, exit=7),
        level_plans={"LOW": "A", "MID": "B", "HIGH": "C"},
    )


def window(index, queue, run_id="run", junction_id="J1"):
    start = T0 + index * WINDOW_MS
    return {
        "run_id": run_id,
        "junction_id": junction_id,
        "window_start": start,
        "window_end": start + WINDOW_MS,
        "avg_queue": queue,
        "min_event_ts_ms": start + 15,
    }


def feed(policy, queues, start=0, **kwargs):
    return [policy.handle(window(start + i, q, **kwargs), now_ms=0) for i, q in enumerate(queues)]


def commands(results):
    return [c for c in results if c]


def test_repository_config_is_valid():
    thresholds = load_thresholds(ROOT / "control/config/thresholds.yaml", load_plan_ids(ROOT / "sim/config/signal_plans.yaml"))
    assert thresholds.level_plans == {"LOW": "A", "MID": "B", "HIGH": "C"}


def test_no_command_while_level_unchanged(thresholds):
    assert commands(feed(DecisionPolicy(thresholds), [1, 3, 5, 5.9, 2, 0])) == []


def test_switches_after_consecutive_windows(thresholds):
    results = feed(DecisionPolicy(thresholds), [7, 8, 7.5])
    assert results[:2] == [None, None]
    command = results[2]
    assert command["level"] == "MID"
    assert command["plan_id"] == "B"
    assert command["source_window_end"] == T0 + 3 * WINDOW_MS
    assert command["source_event_ts_ms"] == T0 + 2 * WINDOW_MS + 15
    assert command["reason"] == "avg_queue>=6 for 3 windows (last=7.50)"


def test_interrupted_streak_starts_over(thresholds):
    assert commands(feed(DecisionPolicy(thresholds), [7, 8, 3, 7, 8])) == []


def test_mixed_upward_windows_count_together_and_use_latest_level(thresholds):
    command = commands(feed(DecisionPolicy(thresholds), [7, 12, 11]))[0]
    assert command["level"] == "HIGH"
    assert command["plan_id"] == "C"


def test_hysteresis_keeps_level_between_exit_and_enter(thresholds):
    policy = DecisionPolicy(thresholds)
    feed(policy, [7, 7, 7])
    assert commands(feed(policy, [5, 4.5, 5, 4, 5.5, 4.2, 5, 5, 5], start=3)) == []


def test_returns_to_low_after_interval(thresholds):
    policy = DecisionPolicy(thresholds)
    feed(policy, [7, 7, 7])
    results = feed(policy, [3, 3, 3, 3, 3, 3], start=3)
    assert results[:5] == [None] * 5
    assert results[5]["level"] == "LOW"
    assert results[5]["plan_id"] == "A"
    assert results[5]["reason"].startswith("avg_queue<4 ")


def test_min_control_interval_delays_change(thresholds):
    policy = DecisionPolicy(thresholds)
    feed(policy, [7, 7, 7])
    results = feed(policy, [12, 12, 12, 12, 12, 12], start=3)
    assert [c is not None for c in results] == [False] * 5 + [True]
    assert results[5]["level"] == "HIGH"


def test_window_gap_resets_streak(thresholds):
    policy = DecisionPolicy(thresholds)
    feed(policy, [7, 7])
    assert commands(feed(policy, [7, 7], start=3)) == []
    assert commands(feed(policy, [7], start=5))[0]["level"] == "MID"


def test_duplicate_or_old_windows_are_ignored(thresholds):
    policy = DecisionPolicy(thresholds)
    feed(policy, [7, 7])
    assert policy.handle(window(1, 7), now_ms=0) is None
    assert policy.handle(window(0, 7), now_ms=0) is None
    assert policy.handle(window(2, 7), now_ms=0)["level"] == "MID"


def test_runs_and_junctions_are_independent(thresholds):
    policy = DecisionPolicy(thresholds)
    for i in range(2):
        assert policy.handle(window(i, 8, junction_id="J1"), now_ms=0) is None
        assert policy.handle(window(i, 8, junction_id="J2"), now_ms=0) is None
        assert policy.handle(window(i, 8, run_id="other"), now_ms=0) is None
    assert policy.handle(window(2, 8, junction_id="J1"), now_ms=0)["junction_id"] == "J1"
    assert policy.handle(window(2, 1, run_id="other"), now_ms=0) is None


def test_missing_fields_are_rejected(thresholds):
    record = window(0, 5)
    del record["avg_queue"]
    with pytest.raises(ValueError, match="avg_queue"):
        DecisionPolicy(thresholds).handle(record, now_ms=0)


@pytest.mark.parametrize("change, message", [
    ({"mid": Band(enter=4, exit=6)}, "MID"),
    ({"high": Band(enter=5, exit=3)}, "HIGH eşikleri"),
    ({"level_plans": {"LOW": "A", "MID": "B", "HIGH": "Z"}}, "Z"),
    ({"metric": "avg_speed"}, "metric"),
])
def test_invalid_thresholds_are_rejected(thresholds, change, message):
    invalid = Thresholds(**{**thresholds.__dict__, **change})
    with pytest.raises(ValueError, match=message):
        validate(invalid, {"A", "B", "C"})
