import pytest
from irops.world.models import Schedule
from pydantic import ValidationError

def test_mini_world_loads(mini):
    assert len(mini.airports) == 2
    assert len(mini.tails) == 2
    assert len(mini.flights) == 6
    oc102_std = next(flight.std for flight in mini.flights if flight.flight_id == "OC102")
    assert oc102_std == 585


def test_sta_before_std_is_refused(mini):
    payload = mini.model_dump()
    flight = payload["flights"][0]
    flight["sta"] = flight["std"] - 5
    with pytest.raises(ValidationError, match="sta.*after.*std"):
        Schedule.model_validate(payload)


def test_off_grid_departure_is_refused(mini):
    payload = mini.model_dump()
    payload["flights"][0]["std"] = 423
    with pytest.raises(ValidationError):
        Schedule.model_validate(payload)

def test_schedule_rejects_unknown_tail(mini):
    payload = mini.model_dump()
    flight = payload["flights"][0]
    flight["tail_id"] = 'TC-SIM999'
    with pytest.raises(ValidationError):
        Schedule.model_validate(payload)

def test_schedule_reject_unknown_airport(mini):
    payload = mini.model_dump()
    flight = payload["flights"][0]
    flight["origin"] = "XXX"
    with pytest.raises(ValidationError):
        Schedule.model_validate(payload)

def test_round_trip(mini):
    assert Schedule.model_validate_json(mini.model_dump_json()) == mini
