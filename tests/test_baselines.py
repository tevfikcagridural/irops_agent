import pytest
from irops.core.baselines import delay_first, cancel_first
from irops.core.cost import score
from irops.core.ops import Delay, Cancel, apply_ops
from irops.world.models import AOG, Scenario, Schedule
from irops.world.generate import DATA_DIR
from irops.core.validator import validate
import json

cased_params = [
    (
        "fixture",
        AOG(tail_id="TC-SIM02", airport="ESB", start=610, return_time=720)
    ),
    (
        "long",
        AOG(tail_id="TC-SIM02", airport="ESB", start=610, return_time=1000)
    ),
    (
        "cascade",
        AOG(tail_id="TC-SIM01", airport="SAW", start=655, return_time=800)
    ),
    (
        "cap_hub",
        AOG(tail_id="TC-SIM01", airport="SAW", start=655, return_time=920)
    ),
    (
        "stranded",
        AOG(tail_id="TC-SIM01", airport="ESB", start=550, return_time=800)
    )
]


def params_for(expectations):
    return [
        pytest.param(aog, expected_op, expected_cancelled, id=case)
        for (case, aog), (expected_op, expected_cancelled) in zip(cased_params, expectations, strict=True)
    ]


@pytest.mark.parametrize(
    "aog, expected_op, expected_cancelled",
    params_for([
        ([Delay(flight_id="OC106", new_std=720)], []),
        ([Cancel(flight_id="OC106", round_trip=False)], ["OC106"]),
        ([Delay(flight_id="OC103", new_std=800),
         Delay(flight_id="OC104", new_std=905)], []),
        ([Cancel(flight_id="OC103")], ["OC103", "OC104"]),
        ([Cancel(flight_id="OC102", round_trip=False), Cancel(
            flight_id="OC103")], ["OC102", "OC103", "OC104"])
    ])
)
def test_delay_first_ops(mini, aog, expected_op, expected_cancelled):
    ops = delay_first(mini, aog)
    assert ops == expected_op
    planned = apply_ops(mini, aog, ops).planned
    assert planned.cancelled == expected_cancelled


@pytest.mark.parametrize(
    "aog, expected_op, expected_cancelled",
    params_for([
        ([Cancel(flight_id="OC106", round_trip=False)], ["OC106"]),
        ([Cancel(flight_id="OC106", round_trip=False)], ["OC106"]),
        ([Cancel(flight_id="OC103")], ["OC103", "OC104"]),
        ([Cancel(flight_id="OC103")], ["OC103", "OC104"]),
        ([Cancel(flight_id="OC102", round_trip=False), Cancel(
            flight_id="OC103")], ["OC102", "OC103", "OC104"])
    ])
)
def test_cancel_first_ops(mini, aog, expected_op, expected_cancelled):
    ops = cancel_first(mini, aog)
    assert ops == expected_op
    planned = apply_ops(mini, aog, ops).planned
    assert planned.cancelled == expected_cancelled


scenario_files = sorted(DATA_DIR.glob("sched-*-aog-*.json"))


@pytest.mark.parametrize(
    "scenario_path",
    scenario_files,
    ids=lambda path: path.stem
)
@pytest.mark.parametrize(
    "baseline_func",
    [delay_first, cancel_first],
    ids=["delay_first", "cancel_first"]
)
def test_baselines_valid_on_all_scenarios(scenario_path, baseline_func):
    with scenario_path.open() as file:
        scenario = Scenario.model_validate(json.loads(file.read()))

    with open(DATA_DIR / f"{scenario.schedule_id}.json", "r") as file:
        schedule = Schedule.model_validate(json.loads(file.read()))

    aog = scenario.aog
    ops = baseline_func(schedule, aog)
    applied_op = apply_ops(baseline=schedule, aog=aog, ops=ops)

    assert applied_op.rejected == []
    assert validate(baseline=schedule, aog=aog,
                    planned=applied_op.planned) == []
    assert score(baseline=schedule, planned=applied_op.planned).total > 0


@pytest.mark.parametrize(
    "scenario_name, b1_expectation, b2_expectation",
    [
        ("sched-01-aog-01", 90, 600),
        ("sched-01-aog-05", 850, 1200),
        ("sched-01-aog-06", 170, 1500),
        ("sched-02-aog-06", 65, 2100),
    ]
)
def test_baseline_cost_pinned(scenario_name, b1_expectation, b2_expectation):
    with open(DATA_DIR / f"{scenario_name}.json", "r") as file:
        scenario = Scenario.model_validate(json.loads(file.read()))

    with open(DATA_DIR / f"{scenario.schedule_id}.json", "r") as file:
        schedule = Schedule.model_validate(json.loads(file.read()))

    aog = scenario.aog
    b1_applied = apply_ops(
        schedule, aog, delay_first(baseline=schedule, aog=aog))
    b2_applied = apply_ops(
        schedule, aog, cancel_first(baseline=schedule, aog=aog))
    assert score(baseline=schedule,
                 planned=b1_applied.planned).total == b1_expectation
    assert score(baseline=schedule,
                 planned=b2_applied.planned).total == b2_expectation
