from irops.agent.tools import _draft, get_situation, get_rotations, find_aircraft
from irops.core.ops import apply_ops, Delay, Cancel, Reassign, Swap
from irops.world.models import Scenario, Schedule
from irops.world.generate import DATA_DIR
import pytest
import json


@pytest.fixture(scope="module")
def load_scenario_and_schedule():
    def load(scenario_id):
        with open(DATA_DIR / f"{scenario_id}.json", "r") as file:
            scenario = Scenario.model_validate(json.loads(file.read()))
        with open(DATA_DIR / f"{scenario.schedule_id}.json", "r") as file:
            schedule = Schedule.model_validate(json.loads(file.read()))
        return scenario, schedule
    return load


def test_draft_empty_log(mini, aog):
    assert _draft(mini, aog, []) == apply_ops(mini, aog, []).planned


def test_situation(mini, aog):
    assert get_situation(baseline=mini, aog=aog, log=[
    ]) == "t0 10:10\nAOG TC-SIM02 at ESB, out of service 10:10-12:00\nHit: OC106 ESB-SAW 10:45-11:55\nTC-SIM01 airborne OC102 ESB-SAW, lands SAW 10:55\nTC-SIM02 on ground ESB, next OC106 ESB-SAW 10:45"


def test_situation_after_fix(mini, aog):
    log = [Delay(flight_id="OC106", new_std=720)]
    assert get_situation(baseline=mini, aog=aog,
                         log=log) == "t0 10:10\nAOG TC-SIM02 at ESB, out of service 10:10-12:00\nHit: none\nTC-SIM01 airborne OC102 ESB-SAW, lands SAW 10:55\nTC-SIM02 on ground ESB, next OC106 ESB-SAW 12:00"


def test_situation_marked_tail(mini, aog):
    log = [Cancel(flight_id="OC106", round_trip=False)]
    assert get_situation(baseline=mini, aog=aog,
                         log=log) == "t0 10:10\nAOG TC-SIM02 at ESB, out of service 10:10-12:00\nHit: none\nTC-SIM01 airborne OC102 ESB-SAW, lands SAW 10:55\nTC-SIM02 on ground ESB, no more flights"


def test_situation_position_is_real(load_scenario_and_schedule):
    scenario, schedule = load_scenario_and_schedule("sched-04-aog-02")
    log = [Reassign(flight_id="OC127", to_tail="TC-SIM05")]
    assert "TC-SIM05 on ground ADB, next OC127 SAW-DIY 13:05" in get_situation(
        baseline=schedule, aog=scenario.aog, log=log)


def test_situation_every_tail(load_scenario_and_schedule):
    scenario, schedule = load_scenario_and_schedule("sched-04-aog-02")
    lines = get_situation(schedule, scenario.aog, []).split("\n")
    assert len(lines) == 3 + len(schedule.tails)
    assert "TC-SIM03 on ground SAW, next OC113 SAW-AYT 14:00" in lines


def test_rotations_default(mini, aog):
    assert get_rotations(mini, aog, [
    ]) == "TC-SIM01 OC103 SAW-ESB 12:00-13:10 | OC104 ESB-SAW 13:45-14:55\nTC-SIM02 OC106 ESB-SAW 10:45-11:55"


def test_rotations_delay_and_cancel(mini, aog):
    log = [Delay(flight_id="OC106", new_std=720), Cancel(flight_id="OC103")]
    assert get_rotations(
        mini, aog, log) == "TC-SIM01 OC103 SAW-ESB 12:00-13:10 X | OC104 ESB-SAW 13:45-14:55 X\nTC-SIM02 OC106 ESB-SAW 12:00-13:10 +75"


def test_rotations_reassigned(mini, aog):
    log = [Reassign(flight_id="OC106", to_tail="TC-SIM01")]
    assert get_rotations(
        mini, aog, log) == "TC-SIM01 OC106 ESB-SAW 10:45-11:55 R | OC103 SAW-ESB 12:00-13:10 | OC104 ESB-SAW 13:45-14:55\nTC-SIM02 (no flights from 10:10)"


def test_rotations_from_time(mini, aog):
    assert get_rotations(mini, aog, [
    ], None, "13:00") == "TC-SIM01 OC104 ESB-SAW 13:45-14:55\nTC-SIM02 (no flights from 13:00)"


def test_rotatations_unknown_tail(mini, aog):
    assert get_rotations(mini, aog, [], ["TC-SIM99"]
                         ) == "TC-SIM99 not in the fleet"


def test_rotations_bad_time(mini, aog):
    assert get_rotations(
        mini, aog, [], None, 'noon') == "Cannot read time 'noon' use HH:MM or HH:MM+1."


def test_rotations_unknown_tail_continues(mini, aog):
    assert get_rotations(mini, aog, log=[], tails=["TC-SIM99", "TC-SIM02"]
                         ) == "TC-SIM99 not in the fleet\nTC-SIM02 OC106 ESB-SAW 10:45-11:55"


def test_rotations_delay_twice(mini, aog):
    assert get_rotations(mini, aog, log=[Delay(flight_id="OC106", new_std=700), Delay(
        flight_id="OC106", new_std=720)], tails=["TC-SIM02"]) == "TC-SIM02 OC106 ESB-SAW 12:00-13:10 +75"


def test_rotations_two_cancels(mini, aog):
    assert get_rotations(mini, aog, log=[Cancel(flight_id="OC103", round_trip=False), Cancel(flight_id="OC104", round_trip=False)], tails=[
                         "TC-SIM01"]) == "TC-SIM01 OC103 SAW-ESB 12:00-13:10 X | OC104 ESB-SAW 13:45-14:55 X"


def test_rotations_swap(load_scenario_and_schedule):
    scenario, schedule = load_scenario_and_schedule("sched-04-aog-02")
    assert get_rotations(schedule, scenario.aog, log=[Swap(flight_a="OC113", flight_b="OC127")], tails=[
                         "TC-SIM03"]) == "TC-SIM03 OC127 SAW-DIY 13:05-15:00 R | OC128 DIY-SAW 15:35-17:30 R | OC129 SAW-GZT 19:05-20:50 R | OC130 GZT-SAW 21:25-23:10 R"


def test_rotations_delayed_and_reassigned(mini, aog):
    log = [Reassign(flight_id="OC106", to_tail="TC-SIM01"),
           Delay(flight_id="OC106", new_std=720)]
    tails = tails = ["TC-SIM01"]
    assert get_rotations(
        mini, aog, log, tails) == "TC-SIM01 OC103 SAW-ESB 12:00-13:10 | OC106 ESB-SAW 12:00-13:10 +75 R | OC104 ESB-SAW 13:45-14:55"


def test_find_aircraft_aog_tail_has_flights(load_scenario_and_schedule):
    scenario, schedule = load_scenario_and_schedule("sched-04-aog-02")
    lines = find_aircraft(schedule, scenario.aog, [],
                          "SAW", "13:00", "14:00").split("\n")
    assert "TC-SIM03 on ground 12:50-14:00, next OC113 SAW-AYT 14:00 (AOG tail, out of service until 17:30)" in lines


def test_find_aircraft(mini, aog):
    assert find_aircraft(mini, aog, [], "SAW", "11:00",
                         "12:00") == "At SAW (MTT 45) between 11:00 and 12:00:\nTC-SIM01 on ground 10:55-12:00, next OC103 SAW-ESB 12:00"


def test_find_aircraft_half_open(mini, aog):
    assert find_aircraft(mini, aog, [], "SAW", "12:00",
                         "13:00") == "No aircraft on the ground at SAW between 12:00 and 13:00."


def test_find_aircraft_none(mini, aog):
    assert find_aircraft(mini, aog, [], "ESB", "12:00",
                         "12:30") == "No aircraft on the ground at ESB between 12:00 and 12:30."


def test_find_aircraft_unknown_airport(mini, aog):
    assert find_aircraft(mini, aog, [], "XXX", "11:00",
                         "12:00") == "XXX is not an operating airport."


def test_find_aircraft_with_log(mini, aog):
    assert find_aircraft(mini, aog, [Cancel(flight_id="OC103")], "SAW", "11:00",
                         "12:00") == "At SAW (MTT 45) between 11:00 and 12:00:\nTC-SIM01 on ground from 10:55, no more flights"


def test_find_aircraft_aog_airport(mini, aog):
    assert find_aircraft(mini, aog, [], "ESB", "10:00",
                         "10:30") == "At ESB (MTT 35) between 10:00 and 10:30:\nTC-SIM02 on ground 10:10-10:45, next OC106 ESB-SAW 10:45 (AOG tail, out of service until 12:00)"


def test_find_aircraft_aog_tail_after_return(mini, aog):
    assert find_aircraft(mini, aog, [Delay(flight_id="OC106", new_std=720)], "SAW", "13:00",
                         "14:00") == "At SAW (MTT 45) between 13:00 and 14:00:\nTC-SIM02 on ground from 13:10, no more flights"


def test_find_aircraft_bad_time(mini, aog):
    assert find_aircraft(mini, aog, [], "SAW", "noon",
                         "12:00") == "Cannot read time 'noon' use HH:MM or HH:MM+1."
