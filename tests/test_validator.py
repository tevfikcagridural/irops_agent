from irops.core.validator import validate
from irops.core.plan import PlannedDay
from irops.world.models import Flight
import copy

def keys(vs):
    return [(v.code, v.tail_id, v.flight_ids) for v in vs]

def test_baseline_clean(mini, ):
    planned = PlannedDay(schedule=mini.model_copy(deep=True), cancelled=[])
    assert keys(validate(mini, None, planned)) == []

def test_continuity_broken(mini):
    schedule = mini.model_copy(deep=True)
    schedule.flights = [flight for flight in schedule.flights if flight.flight_id != "OC103"]
    planned = PlannedDay(schedule=schedule, cancelled=["OC103"])
    assert keys(validate(mini, None, planned)) == [("CONTINUITY", "TC-SIM01", ["OC102", "OC104"])]

def test_turn_too_short(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC101":
            flight.std, flight.sta = 485, 555
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == [("TURN", "TC-SIM01", ["OC101", "OC102"])]

def test_turn_propagated_delay_ok(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC101":
            flight.std, flight.sta = 485, 555
        elif flight.flight_id == "OC102":
            flight.std, flight.sta = 590, 660
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(mini, None, planned)) == []

def test_aog_departure_in_window(mini, aog):
    planned = PlannedDay(schedule=mini.model_copy(deep=True), cancelled=[])
    assert keys(validate(baseline=mini, aog=aog, planned=planned)) == [("AOG", "TC-SIM02", ["OC106"])]

def test_aog_depart_at_return_time_ok(mini, aog):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == 'OC106':
            flight.std, flight.sta = 720, 790
            continue
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(mini, aog, planned)) == []

def test_coverage_flight_vanished(mini):
    schedule = mini.model_copy(deep=True)
    schedule.flights = [flight for flight in schedule.flights if flight.flight_id != "OC104"]
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(mini, None, planned)) == [("COVERAGE", None, ["OC104"])]

def test_coverage_round_trip_cancel_ok(mini,):
    schedule = mini.model_copy(deep=True)
    schedule.flights = [flight for flight in schedule.flights if flight.flight_id not in ["OC103", "OC104"]]
    planned = PlannedDay(schedule=schedule, cancelled=["OC103", "OC104"])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) ==[]

def test_frozen_flight_changed(mini, aog):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC105":
            flight.std, flight.sta = 545, 615
        elif flight.flight_id == "OC106":
            flight.std, flight.sta = 720, 790
        else:
            continue
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=aog, planned=planned)) == [("FROZEN", "TC-SIM02", ["OC105"])]

def test_frozen_flight_later_flights_editable(mini, aog):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC103":
            flight.std, flight.sta = 750, 820
        elif flight.flight_id == "OC104":
            flight.std, flight.sta = 855, 925
        elif flight.flight_id == "OC106":
            flight.std, flight.sta = 720, 790
        else:
            continue
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=aog, planned=planned)) == []

def test_early_departure(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC103":
            flight.std, flight.sta = 715, 785
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == [("EARLY", "TC-SIM01", ["OC103"])]

def test_small_delay_ok(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC106":
            flight.std, flight.sta = 650, 720
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == []

def test_delay_cap_exceeeded(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC106":
            flight.std, flight.sta = 830, 900
        else:
            continue
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == [("DELAY_CAP", "TC-SIM02", ["OC106"])]

def test_delay_cap_exact_ok(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC106":
            flight.std, flight.sta = 825, 895
        else:
            continue
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == []

def test_consistency_wrong_sta(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC106":
            flight.sta = 720
        else:
            continue
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == [("CONSISTENCY", "TC-SIM02", ["OC106"])]

def test_consistency_delayed_ok(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC106":
            flight.std, flight.sta = 675, 745
        else:
            continue
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == []

def test_unknown_flight_no_crash(mini):
    schedule = mini.model_copy(deep=True)
    schedule.flights = schedule.flights + [Flight(flight_id="OC999", pair_id="P9", tail_id="TC-SIM02", origin="SAW", dest="ESB", std=1000, sta=1070)]
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == [("COVERAGE", None, ["OC999"])]

def test_mixed_violations_sorted_no_crash(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC106":
            flight.sta = 720
    schedule.flights = [f for f in schedule.flights if f.flight_id != "OC104"]
    planned = PlannedDay(schedule=schedule, cancelled=[])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == [("COVERAGE", None, ["OC104"]), ("CONSISTENCY", "TC-SIM02", ["OC106"])]

def test_first_round_trip_cancel_ok(mini):
    schedule = mini.model_copy(deep=True)
    schedule.flights = [f for f in schedule.flights if f.flight_id not in ["OC101","OC102"]]
    planned = PlannedDay(schedule=schedule, cancelled=["OC101", "OC102"])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == []

def test_frozen_flight_cancelled(mini, aog):
    schedule = mini.model_copy(deep=True)
    schedule.flights = [f for f in schedule.flights if f.flight_id not in ["OC101","OC102"]]
    planned = PlannedDay(schedule=schedule, cancelled=["OC101", "OC102"])
    assert keys(validate(baseline=mini, aog=aog, planned=planned)) == [("AOG","TC-SIM02",["OC106"]), ("FROZEN","TC-SIM01",["OC101"]), ("FROZEN","TC-SIM01",["OC102"])]

def test_coverage_missing_and_uknown(mini):
    schedule = mini.model_copy(deep=True)
    schedule.flights = [f for f in schedule.flights if f.flight_id != "OC104"]
    planned = PlannedDay(schedule=schedule, cancelled=["OC999"])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == [("COVERAGE",None,["OC104"]), ("COVERAGE",None,["OC999"])]

def test_validate_does_not_mutate_inputs(mini):
    baseline = mini.model_copy(deep=True)
    baseline.flights.reverse()
    reverse_flights = copy.deepcopy([f.flight_id for f in baseline.flights])
    planned = PlannedDay(schedule=baseline, cancelled=[])
    validate(baseline=baseline, aog=None, planned=planned)
    assert [f.flight_id for f in baseline.flights] == reverse_flights

def test_coverage_duplicated(mini):
    planned = PlannedDay(schedule=mini.model_copy(deep=True), cancelled=["OC103"])
    assert keys(validate(baseline=mini, aog=None, planned=planned)) == [("COVERAGE", None, ["OC103"])]
