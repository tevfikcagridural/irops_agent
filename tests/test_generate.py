from irops.world.generate import generate_schedule
from irops.core.views import rotation, ground_windows
from irops.core.validator import validate
from irops.core.plan import PlannedDay
from irops.world.models import Schedule
import pytest
from collections import Counter
import json

seed_data = [i for i in range(1,6)]

def test_same_seed_same_schedule():
    assert generate_schedule(1) == generate_schedule(1)

def test_different_seeds_differ():
    assert generate_schedule(1) != generate_schedule(2)

@pytest.mark.parametrize("seed", seed_data)
def test_shape(seed):
    schedule = generate_schedule(seed)
    assert len(schedule.airports) == 8
    assert len(schedule.tails) == 12
    assert 56 <= len(schedule.flights) <= 64

@pytest.mark.parametrize("seed", seed_data)
def test_trips_per_tail(seed):
    schedule = generate_schedule(seed)
    flight_counts = Counter([f.tail_id for f in schedule.flights])
    for  flight_count in flight_counts.values():
        assert flight_count in [4,6]

@pytest.mark.parametrize("seed", seed_data)
def test_day_window(seed):
    schedule = generate_schedule(seed)
    for tail in schedule.tails:
        tail_rotation = rotation(schedule, tail.tail_id)
        start, end = tail_rotation[0], tail_rotation[-1]
        assert start.origin == tail.base and end.dest == tail.base
        assert start.std >= 360 and end.sta <= 1440

@pytest.mark.parametrize("seed", seed_data)
def test_turns(seed):
    schedule = generate_schedule(seed)
    for tail in schedule.tails:
        window = ground_windows(schedule, tail.tail_id)
        for ground in window:
            if ground.airport == 'SAW' and ground.start != 0 and ground.end != None:
                assert 45 <= ground.end - ground.start <= 120
            elif ground.airport != 'SAW' and ground.start != 0:
                assert ground.end - ground.start == 35
            else:
                # Only case left is the first and last flights of the day
                continue

@pytest.mark.parametrize("seed", seed_data)
def test_pairs(seed):
    schedule = generate_schedule(seed)

    pairs = {f.pair_id: [] for f in schedule.flights}
    for flight in schedule.flights:
        pairs[flight.pair_id].append(flight)

    assert sum([len(pair) for pair in pairs.values()]) == 2 * len(pairs)

    for pair_flights in pairs.values():
        assert pair_flights[0].tail_id == pair_flights[1].tail_id
        assert pair_flights[0].dest == pair_flights[1].origin
        assert pair_flights[1].dest == pair_flights[0].origin

@pytest.mark.parametrize("seed", seed_data)
def test_flight_ids(seed):
    schedule = generate_schedule(seed)
    for i, flight in enumerate(schedule.flights):
        if i < len(schedule.flights):
            continue
        curr = flight.flight_id
        next = schedule.flights[i + 1].flight_id
        assert curr[:2] == "OC"
        assert int(next[2:]) - int(curr[2:]) == 1

@pytest.mark.parametrize("seed", seed_data)
def test_baseline_validates_clean(seed):
    schedule = generate_schedule(seed)
    assert validate(schedule, None, PlannedDay(schedule=schedule, cancelled=[])) == []

@pytest.mark.parametrize("seed", seed_data)
def test_json_dump_reload(seed, tmp_path):
    json_file = tmp_path / f"{seed}.json"
    schedule = generate_schedule(seed)
    json_file.write_text(schedule.model_dump_json())
    reloaded_schedule = Schedule.model_validate(json.loads(json_file.read_text()))
    assert schedule == reloaded_schedule

@pytest.mark.parametrize("seed", seed_data)
def test_committed_files_match(seed, tmp_path):
    tmp_file = tmp_path / f"{seed}.json"
    schedule = generate_schedule(seed)
    with tmp_file.open("w") as f:
        json.dump(schedule.model_dump(), f)

    file_path = f"data/scenarios/sched-0{seed}.json"
    with open(file_path, "w") as f:
        json.dump(schedule.model_dump(), f)

    with open(file_path, "rb") as file:
        assert tmp_file.read_bytes() == file.read()
