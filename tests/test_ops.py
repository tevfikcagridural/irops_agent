from irops.core.ops import apply_ops, Delay, Reassign, Swap, Cancel, Rejected
from irops.core.validator import validate
import pytest

def test_empty_ops_returns_baseline(mini, ):
    applied_result = apply_ops(baseline=mini, aog=None, ops=[])
    assert applied_result.rejected == []
    assert applied_result.planned.cancelled == []
    assert applied_result.planned.schedule == mini

def test_delay_moves_std_and_sta(mini):
    ops = [Delay(flight_id="OC106", new_std=720)]
    applied_result = apply_ops(baseline=mini, aog=None, ops=ops)
    modified_flight = next(f for f in applied_result.planned.schedule.flights if f.flight_id == "OC106")
    assert validate(mini, None, applied_result.planned) == []
    assert modified_flight.std == 720
    assert modified_flight.sta == 790

def test_delay_is_absolute(mini):
    ops = [Delay(flight_id="OC106", new_std=720), Delay(flight_id="OC106", new_std=700)]
    applied_result= apply_ops(baseline=mini, aog=None, ops=ops)
    modified_flight = next(f for f in applied_result.planned.schedule.flights if f.flight_id == "OC106")
    assert modified_flight.std == 700
    assert modified_flight.sta == 770

@pytest.mark.parametrize(
    "flight_id, std, expected_code",
    [
        ("OC999", 720, "UNKNOWN_FLIGHT"),
        ("OC105", 600, "FROZEN"),
        ("OC106", 722, "OFF_GRID"),
        ("OC106", 640, "BEFORE_STD")
    ]
)
def test_delay_rejected(mini, aog, flight_id, std, expected_code):
    ops = [Delay(flight_id=flight_id, new_std=std)]
    applied_result = apply_ops(baseline=mini, aog=aog, ops=ops)
    assert applied_result.rejected[0].code == expected_code

def test_delay_cap_is_accepted(mini):
    ops = [Delay(flight_id="OC106", new_std=900)]
    applied_result = apply_ops(baseline=mini, aog=None, ops=ops)
    assert applied_result.rejected == []
    violations = validate(baseline=mini, aog=None, planned=applied_result.planned)
    assert "DELAY_CAP" in [v.code for v in violations]

def test_reassign(mini):
    ops = [Reassign(flight_id="OC106", to_tail="TC-SIM01")]
    applied_result = apply_ops(baseline=mini, aog=None, ops=ops)
    modified_flight = next(f for f in applied_result.planned.schedule.flights if f.flight_id == "OC106")
    assert modified_flight.tail_id == "TC-SIM01"

@pytest.mark.parametrize(
    "flight_id, tail_id, expected_code",
    [
        ("OC999", "TC-SIM01", "UNKNOWN_FLIGHT"),
        ("OC106", "TC-SIM99", "UNKNOWN_TAIL"),
        ("OC105", "TC-SIM01", "FROZEN"),
        ("OC105", "TC-SIM99", "FROZEN")
    ]
)
def test_reassign_rejected(mini, aog, flight_id, tail_id, expected_code):
    ops = [Reassign(flight_id=flight_id, to_tail=tail_id)]
    applied_result = apply_ops(baseline=mini, aog=aog, ops=ops)
    assert applied_result.rejected[0].code == expected_code


def test_swap_exchanges_rotation_tails(mini):
    ops = [Swap(flight_a="OC102", flight_b="OC106")]
    applied_result = apply_ops(baseline=mini, aog=None, ops=ops)
    applied_flights = {f.flight_id: f.tail_id for f in applied_result.planned.schedule.flights}
    assert applied_flights == {
    "OC101": "TC-SIM01", "OC102": "TC-SIM02", "OC103": "TC-SIM02",
    "OC104": "TC-SIM02", "OC105": "TC-SIM02", "OC106": "TC-SIM01",
}

@pytest.mark.parametrize(
    "with_aog, flight_a, flight_b, expected_code",
    [
        (True, "OC103", "OC106", "DIFFERENT_ORIGIN"),
        (True, "OC102", "OC106", "FROZEN"),
        (False, "OC101", "OC103", "SAME_TAIL")
    ]
)
def test_swap_rejected(mini, aog, with_aog, flight_a, flight_b, expected_code):
    ops = [Swap(flight_a=flight_a, flight_b=flight_b)]
    if with_aog:
        applied_result = apply_ops(baseline=mini, aog=aog, ops=ops)
    else:
        applied_result = apply_ops(baseline=mini, aog=None, ops=ops)
    assert applied_result.rejected[0].code == expected_code

def test_cancel_round_trip(mini):
    ops = [Cancel(flight_id="OC103")]
    applied_result = apply_ops(baseline=mini, aog=None, ops=ops)
    assert applied_result.planned.cancelled == ["OC103", "OC104"]
    assert len(applied_result.planned.schedule.flights) == 4

def test_cancel_single_leg(mini):
    ops = [Cancel(flight_id="OC106", round_trip=False)]
    applied_result = apply_ops(baseline=mini, aog=None, ops=ops)
    assert applied_result.planned.cancelled == ["OC106"]

def test_cancel_round_trip_frozen_partner(mini, aog):
    ops = [Cancel(flight_id="OC106")]
    applied_result = apply_ops(baseline=mini, aog=aog, ops=ops)
    assert applied_result.rejected[0].code == "FROZEN"
    assert "round_trip=False" in applied_result.rejected[0].message
    assert applied_result.planned.cancelled == []

def test_cancel_twice(mini):
    ops = [Cancel(flight_id="OC103"), Cancel(flight_id="OC103")]
    applied_result = apply_ops(baseline=mini, aog=None, ops=ops)
    rejection = applied_result.rejected[0]
    assert rejection.index == 1
    assert rejection.code == "CANCELLED"

def test_cancel_both_legs_frozen(mini, aog):
    ops = [Cancel(flight_id="OC106")]
    applied_result = apply_ops(baseline=mini, aog=aog.model_copy(update={"start": 700}), ops=ops)
    assert applied_result.rejected[0].code == "FROZEN"
    assert "OC106" in applied_result.rejected[0].message
    assert "round_trip" not in applied_result.rejected[0].message

def test_bad_op_does_not_block_later_ops(mini):
    ops = [Delay(flight_id="OC999", new_std=720), Delay(flight_id="OC106", new_std=720)]
    applied_result = apply_ops(baseline=mini, aog=None, ops=ops)
    assert applied_result.rejected[0].index == 0
    assert applied_result.rejected[0].code == "UNKNOWN_FLIGHT"
    assert next(f for f in applied_result.planned.schedule.flights if f.flight_id == "OC106").std == 720

def test_does_not_mutate_baseline(mini):
    copy = mini.model_copy(deep=True)
    ops = [Cancel(flight_id="OC103"), Delay(flight_id="OC106", new_std=720)]
    apply_ops(baseline=copy, aog=None, ops=ops)
    assert mini == copy

def test_replay_is_deterministic(mini):
    ops1 = [Delay(flight_id="OC106", new_std=700)]
    applied_result1= apply_ops(baseline=mini, aog=None, ops=ops1)
    ops2 = [Delay(flight_id="OC106", new_std=700)]
    applied_result2 = apply_ops(baseline=mini, aog=None, ops=ops2)
    assert applied_result1 == applied_result2
