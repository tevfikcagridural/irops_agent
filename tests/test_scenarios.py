import pytest
from irops.world.generate import generate_scenarios, generate_schedule, SPLIT_COUNTS, STRATA, DATA_DIR, write_json
from irops.world.load import load_scenario
from irops.world.models import Schedule
from irops.core.plan import PlannedDay
from irops.core.validator import validate
from collections import Counter
import json

@pytest.fixture(scope="module")
def scenarios():
    return generate_scenarios([generate_schedule(s) for s in range(1, 6)])

@pytest.fixture(scope="module")
def load_schedule():
    def load(schedule_id):
        with open(DATA_DIR / f"{schedule_id}.json", "r") as file:
            return Schedule.model_validate(json.loads(file.read()))

    return load

def test_count_and_ids(scenarios):
    ids = [s.scenario_id for s in scenarios]

    assert sorted(list(set(ids))) == sorted(ids)

    assert len(ids) == 5 * sum([v[0] for v in SPLIT_COUNTS.values()])
    distribution = {id[:8]: None for id in ids}
    for k in distribution.keys():
        distribution[k] = sum([int(id[-2:]) for id in ids if id[:8] ==k ])

    for k in distribution.keys():
        assert distribution[k] == 55

def test_split_counts(scenarios):
    assert len([s for s in scenarios if s.split == 'dev']) == 10
    assert len([s for s in scenarios if s.split == 'test']) == 40

def test_stratum_counts(scenarios):
    counts = Counter((s.stratum, s.split) for s in scenarios)

    reconstructed_split_counts = {k[0]: [] for k in counts.keys()}
    for k, v in counts.items():
        reconstructed_split_counts[k[0]].append(v)
    for i, j in reconstructed_split_counts.items():
        reconstructed_split_counts[i] = tuple(sorted(j))

    assert reconstructed_split_counts == SPLIT_COUNTS

def test_airport_matches_stratum(scenarios):
    for s in scenarios:
        if s.stratum.startswith("hub-"):
            assert s.aog.airport == "SAW"
        if s.stratum.startswith("spoke-"):
            assert s.aog.airport != "SAW"

def test_duration_in_range(scenarios):
    for s in scenarios:
        time_duration = s.aog.return_time - s.aog.start
        lo, hi = STRATA[s.stratum][1], STRATA[s.stratum][2]
        assert lo <= time_duration < hi
        assert time_duration % 5 == 0

def test_start_is_an_arrival(scenarios, load_schedule):
    for s in scenarios:
        schedule = load_schedule(s.schedule_id)

        assert any([f.dest==s.aog.airport and f.sta==s.aog.start for f in schedule.flights if f.tail_id == s.aog.tail_id])

def test_return_by_2200(scenarios):
    for s in scenarios:
        assert s.aog.return_time <= 1320

def test_aog_hits_a_flight(scenarios, load_schedule):
    for s in scenarios:
        schedule = load_schedule(s.schedule_id)
        violations = validate(schedule, s.aog, PlannedDay(schedule=schedule, cancelled=[]))
        assert len([v for v in violations if v.code == 'AOG']) >= 1

def test_cancel_rest_of_day_is_valid(scenarios, load_schedule):
    for s in scenarios:
        schedule = load_schedule(s.schedule_id)

        flights_to_cancel = [f.flight_id for f in schedule.flights if f.tail_id == s.aog.tail_id and f.std >= s.aog.start]
        new_schedule = schedule.model_copy(deep=True)
        new_schedule.flights = [f for f in schedule.flights if f.flight_id not in flights_to_cancel]

        violations = validate(schedule, s.aog, PlannedDay(schedule=new_schedule, cancelled=flights_to_cancel))
        assert violations == []

def test_no_duplicate_aogs(scenarios):
    aogs = []
    for s in scenarios:
        aogs.append((s.schedule_id, s.aog.tail_id, s.aog.start))
    assert sorted(aogs) == sorted(set(aogs))

def test_deterministic(scenarios):
    gen1 = generate_scenarios([generate_schedule(i) for i in range(1,6)])
    gen2 = generate_scenarios([generate_schedule(i) for i in range(1,6)])
    assert gen1 == gen2

def test_committed_scenarios_match(scenarios, tmp_path):
    for s in scenarios:
        tmp_file = tmp_path / f"{s.scenario_id}.json"
        write_json(s, tmp_file)
        assert (DATA_DIR / f"{s.scenario_id}.json").read_bytes() == tmp_file.read_bytes()

def test_load_scenario():
    schedule, scenario = load_scenario("sched-04-aog-02")
    assert schedule.schedule_id == "sched-04"
    assert scenario.aog.tail_id == "TC-SIM03"

def test_load_unknown_raises():
    with pytest.raises(FileNotFoundError):
        schedule, scenario = load_scenario("not_existing_scenario")
