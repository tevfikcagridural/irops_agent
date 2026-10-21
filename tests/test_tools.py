from irops.agent.tools import _draft, get_situation, get_rotations, find_aircraft
from irops.core.ops import apply_ops, Delay, Cancel

def test_draft_empty_log(mini,aog):
    assert _draft(mini, aog, []) == apply_ops(mini, aog, []).planned

def test_situation(mini, aog):
    assert get_situation(baseline=mini, aog=aog, log=[]) == "t0 10:10\nAOG TC-SIM02 at ESB, out of service 10:10-12:00\nHit: OC106 ESB-SAW 10:45-11:55\nTC-SIM01 airborne OC102 ESB-SAW, lands SAW 10:55\nTC-SIM02 on ground ESB, next OC106 ESB-SAW 10:45"

def test_situation_after_fix(mini, aog):
    log = [Delay(flight_id="OC106", new_std=720)]
    assert get_situation(baseline=mini, aog=aog, log=log) == "t0 10:10\nAOG TC-SIM02 at ESB, out of service 10:10-12:00\nHit: none\nTC-SIM01 airborne OC102 ESB-SAW, lands SAW 10:55\nTC-SIM02 on ground ESB, next OC106 ESB-SAW 12:00"

def test_rotations_default(mini, aog):
    assert get_rotations(mini, aog, []) == "TC-SIM01 OC103 SAW-ESB 12:00-13:10 | OC104 ESB-SAW 13:45-14:55\nTC-SIM02 OC106 ESB-SAW 10:45-11:55"

def test_rotation_delay_and_cancel(mini, aog):
    log = [Delay(flight_id="OC106", new_std=720), Cancel(flight_id="OC103")]
    assert get_rotations(mini, aog, log) == "TC-SIM01 OC103 SAW-ESB 12:00-13:10 X | OC104 ESB-SAW 13:45-14:55 X\nTC-SIM02 OC106 ESB-SAW 12:00-13:10 +75"

def test_rotatations_unknown_tail(mini, aog):
    assert get_rotations(mini, aog, [], ["TC-SIM99"]) == "TC-SIM99 not in the fleet"

def test_rotations_bad_time(mini, aog):
    assert get_rotations(mini, aog, [], None, 'noon') == "Cannot read time 'noon' use HH:MM or HH:MM+1."

def test_find_aircraft(mini, aog):
    assert find_aircraft(mini, aog, [], "SAW", "11:00", "12:00") == "At SAW (MTT 45) between 11:00 and 12:00:\nTC-SIM01 on ground 10:55-12:00, next OC103 SAW-ESB 12:00\nTC-SIM02 on ground 11:55, no more flights (AOG tail, out of service until 12:00)"

def test_find_aircraft_half_open(mini, aog):
    assert find_aircraft(mini, aog, [], "SAW", "12:00", "13:00") == "At SAW (MTT 45) between 12:00 and 13:00:\nTC-SIM02 on ground 11:55, no more flights (AOG tail, out of service until 12:00)"

def test_find_aircraft_none(mini, aog):
    assert find_aircraft(mini, aog, [], "ESB", "12:00", "12:30") == "No aircraft on the ground at ESB between 12:00 and 12:30."

def test_find_aircraft_unknown_airport(mini, aog):
    assert find_aircraft(mini, aog, [], "XXX", "11:00", "12:00") == "XXX is not an operating airport."

def test_find_aircraft_with_log(mini, aog):
    assert find_aircraft(mini, aog, [Cancel(flight_id="OC103")], "SAW", "11:00", "12:00") == "At SAW (MTT 45) between 11:00 and 12:00:\nTC-SIM01 on ground 10:55, no more flights\nTC-SIM02 on ground 11:55, no more flights (AOG tail, out of service until 12:00)"
