import pytest
from irops.core.views import block_time, rotation, GroundWindow, ground_windows, on_ground_at, parse_hhmm, hhmm
from irops.world.models import Airport, Flight, Tail

def test_block_time_saw_to_esb(mini):
    flight_oc101 = next(flight for flight in mini.flights if flight.flight_id == "OC101")
    assert block_time(mini, flight_oc101) == 70

def test_block_time_esb_to_saw(mini):
    flight_oc102 = next(flight for flight in mini.flights if flight.flight_id == "OC102")
    assert block_time(mini, flight_oc102) == 70

def test_block_time_refuses_hub_to_hub(mini):
    flight = Flight(
        flight_id="OC107",
        pair_id="P4",
        tail_id="TC-SIM02",
        origin="SAW",
        dest="SAW",
        std= 0,
        sta= 70
    )
    payload = mini.model_copy(deep=True, update={"flights": [flight]})
    with pytest.raises(ValueError):
        block_time(payload, flight)

def test_block_time_refuses_spoke_to_spoke(mini):
    flight = Flight(
        flight_id="OC108",
        pair_id="P4",
        tail_id="TC-SIM02",
        origin="ESB",
        dest="ADB",
        std= 0,
        sta= 70
    )
    airport = Airport(
        code="ADB",
        role="spoke",
        block_time=90,
        mtt=35
    )
    payload = mini.model_copy(deep=True, update={"flights": [flight], "airports": mini.airports + [airport]})
    with pytest.raises(ValueError):
        block_time(payload, flight)

def test_rotation_sim01(mini):
    expectation = ["OC101", "OC102", "OC103", "OC104"]
    flight_ids = [flight.flight_id for flight in rotation(mini, "TC-SIM01")]
    assert flight_ids == expectation

def test_rotation_sorts(mini):

    initial_rotated = [flight.flight_id for flight in rotation(mini, "TC-SIM01")]

    payload = mini.model_copy(deep=True)
    payload.flights.sort(key= lambda flight: flight.std, reverse=True)
    reverse_back_rotated = [flight.flight_id for flight in rotation(payload, "TC-SIM01")]
    assert  reverse_back_rotated == initial_rotated

def test_rotation_unknown_tail(mini):
    with pytest.raises(ValueError):
        rotation(mini, 'TC-SIM99')

@pytest.mark.parametrize(
        "tail_id, expectation",
        [
            (
                "TC-SIM01",
                [
                    GroundWindow(airport="SAW", start=0, end=480),
                    GroundWindow(airport="ESB", start=550, end=585),
                    GroundWindow(airport="SAW", start=655, end=720),
                    GroundWindow(airport="ESB", start=790, end=825),
                    GroundWindow(airport="SAW", start=895, end=None),
                ],
            ),
                        (
                "TC-SIM02",
                [
                    GroundWindow(airport="SAW", start=0, end=540),
                    GroundWindow(airport="ESB", start=610, end=645),
                    GroundWindow(airport="SAW", start=715, end=None),
                ],
            )
        ]
)
def test_ground_windows(mini, tail_id, expectation):
    assert ground_windows(mini, tail_id) == expectation

@pytest.mark.parametrize(
        "tail_id, expectation",
        [
            ("TC-SIM03", [GroundWindow(airport="SAW", start=0, end=None)])
        ]
)
def test_ground_windows_no_flights(mini, tail_id, expectation):
    payload = mini.model_copy(deep=True)
    payload.tails.append(Tail(tail_id="TC-SIM03"))
    assert ground_windows(payload, tail_id) == expectation

@pytest.mark.parametrize(
        "tail_id, t, expectation",
        [
            ("TC-SIM01", 420, "SAW"),
            ("TC-SIM01", 480, None),
            ("TC-SIM01", 550, "ESB"),
            ("TC-SIM01", 660, "SAW"),
            ("TC-SIM01", 750, None),
            ("TC-SIM01", 1200, "SAW")
        ]
)
def test_on_ground_at(mini, tail_id, t, expectation):
    assert on_ground_at(schedule=mini, tail_id=tail_id, t=t) == expectation


@pytest.mark.parametrize(
        "tail_id, expectation",
        [
            (
                "TC-SIM02",
                [
                    GroundWindow(airport="SAW", start=0, end=540),
                    GroundWindow(airport="ESB", start=610, end=None),
                ],
            )
        ]
)
def test_ground_windows_one_flight(mini,tail_id,  expectation):
    payload = mini.model_copy(deep=True)
    payload.flights = [flight for flight in payload.flights if flight.flight_id != "OC106"]

    assert ground_windows(payload, tail_id) == expectation

@pytest.mark.parametrize(
        "time_string, expectation",
        [
            ("06:00", 360),
            ("23:55", 1435),
            ("00:40+1", 1480)
        ]
)
def test_parse_hhmm(time_string, expectation):
    assert parse_hhmm(time_string) == expectation

def test_hhmm_to_parse_hhmm():
    for t in range(0, 2880, 5):
        assert parse_hhmm(hhmm(t)) == t


faulty_times = [
        "7:05",
        "24:00",
        "12:60",
        "12:00+2",
        "noon"
    ]
@pytest.mark.parametrize("time_string", faulty_times, ids=faulty_times)
def test_parse_hhmm_rejects(time_string):
    with pytest.raises(ValueError):
        parse_hhmm(time_string)
