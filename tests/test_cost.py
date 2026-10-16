from irops.core.cost import score, Cost
from irops.core.ops import apply_ops, Delay, Cancel, Swap
from irops.core.plan import PlannedDay

def test_score_untouched_is_zero(mini):
    zero_cost = Cost(delay_minutes=0,cancelled=0,reassigned=0,mispositioned=[],total=0)
    assert score(mini, PlannedDay(schedule=mini)) == zero_cost

def test_score_delay(mini, aog):
    plan = apply_ops(mini, aog, [Delay(flight_id="OC106", new_std=720)]).planned
    expected_cost = Cost(delay_minutes=75, cancelled=0, reassigned=0, mispositioned=[], total=75)
    assert score(baseline=mini, planned=plan) == expected_cost

def test_score_delay_sums_flights(mini, aog):
    plan = apply_ops(mini, aog, [Delay(flight_id="OC106", new_std=720), Delay(flight_id="OC104", new_std=840)]).planned
    expected_cost = Cost(delay_minutes=90, cancelled=0, reassigned=0, mispositioned=[], total=90)
    assert score(baseline=mini, planned=plan) == expected_cost

def test_score_cancel_round_trip(mini):
    plan = apply_ops(mini, None, [Cancel(flight_id="OC103")]).planned
    expected_cost = Cost(delay_minutes=0, cancelled=2, reassigned=0, mispositioned=[], total=600)
    assert score(baseline=mini, planned=plan) == expected_cost

def test_score_one_leg_mispositions(mini):
    plan = apply_ops(mini, None, [Cancel(flight_id="OC104", round_trip=False)]).planned
    expected_cost = Cost(delay_minutes=0, cancelled=1, reassigned=0, mispositioned=["TC-SIM01"], total=900)
    assert score(baseline=mini, planned=plan) == expected_cost

def test_score_swap_counts_every_moved_flight(mini):
    plan = apply_ops(mini, None, [Swap(flight_a="OC101", flight_b="OC105")]).planned
    expected_cost = Cost(delay_minutes=0, cancelled=0, reassigned=6, mispositioned=[], total=60)
    assert score(baseline=mini, planned=plan) == expected_cost

def test_score_aog_tail_stays_out(mini, aog):
    plan = apply_ops(mini, aog, [Cancel(flight_id="OC106", round_trip=False)]).planned
    expected_cost = Cost(delay_minutes=0, cancelled=1, reassigned=0, mispositioned=["TC-SIM02"], total=900)
    assert score(baseline=mini, planned=plan) == expected_cost

def test_score_never_rewards_early(mini):
    schedule = mini.model_copy(deep=True)
    for f in schedule.flights:
        if f.flight_id == "OC101":
            f.std, f.sta = 470, 540
    zero_cost = Cost(delay_minutes=0, cancelled=0, reassigned=0, mispositioned=[], total=0)
    assert score(baseline=mini, planned=PlannedDay(schedule=schedule, cancelled=[])) == zero_cost

def test_score_ignores_unknown_flight(mini):
    schedule = mini.model_copy(deep=True)
    schedule.flights = [f.model_copy(update={"flight_id": "OC999"}, deep=True)  if f.flight_id == "OC101" else f for f in mini.flights]
    zero_cost = Cost(delay_minutes=0, cancelled=0, reassigned=0, mispositioned=[], total=0)
    assert score(mini, PlannedDay(schedule=schedule, cancelled=[])) == zero_cost
