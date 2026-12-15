from pathlib import Path

import pytest

from signal_plans import Split, load_signal_plans

ROOT = Path(__file__).resolve().parents[2]

PLANS = """
default_plan: A
yellow_s: 6
plans:
  A:
    main_green_s: 39
    side_green_s: 39
  B:
    main_green_s: 45
    side_green_s: 33
    junctions:
      J2:
        main_green_s: 28
        side_green_s: 50
main_phase:
  J1: 0
  J2: 2
"""


@pytest.fixture
def plans_file(tmp_path):
    def write(text=PLANS):
        path = tmp_path / "signal_plans.yaml"
        path.write_text(text, encoding="utf-8")
        return path
    return write


def test_repository_plans_load():
    plans = load_signal_plans(ROOT / "sim/config/signal_plans.yaml")
    assert plans.default_plan in plans.plans
    assert set(plans.main_phase) == {"J1", "J2", "J3"}
    for plan_id in plans.plans:
        for junction_id in plans.main_phase:
            assert len(plans.durations(plan_id, junction_id)) == 4


def test_durations_follow_main_phase(plans_file):
    plans = load_signal_plans(plans_file())
    assert plans.durations("B", "J1") == [45, 6, 33, 6]


def test_junction_override_is_applied_on_its_main_phase(plans_file):
    plans = load_signal_plans(plans_file())
    assert plans.plans["B"].split_for("J2") == Split(28, 50)
    assert plans.durations("B", "J2") == [50, 6, 28, 6]
    assert plans.durations("A", "J2") == [39, 6, 39, 6]


@pytest.mark.parametrize("old, new, message", [
    ("default_plan: A", "default_plan: Z", "default_plan"),
    ("J2: 2\n", "J2: 1\n", "main_phase"),
    ("      J2:\n        main", "      J9:\n        main", "J9"),
])
def test_invalid_plans_are_rejected(plans_file, old, new, message):
    with pytest.raises(ValueError, match=message):
        load_signal_plans(plans_file(PLANS.replace(old, new)))
