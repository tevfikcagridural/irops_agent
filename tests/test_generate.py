from irops.world.generate import generate_schedule, write_json, DATA_DIR
from irops.core.views import rotation, ground_windows
from irops.core.validator import validate
from irops.core.plan import PlannedDay
from irops.world.models import Schedule
import pytest
from collections import Counter
import json
from pathlib import Path

SEED_DATA = [i for i in range(1,6)]

def test_same_seed_same_schedule():
    assert generate_schedule(1) == generate_schedule(1)

def test_different_seeds_differ():
    assert generate_schedule(1) != generate_schedule(2)

@pytest.mark.parametrize("seed", SEED_DATA)
def test_shape(seed):
    schedule = generate_schedule(seed)
    assert len(schedule.airports) == 8
    assert len(schedule.tails) == 12
    assert 56 <= len(schedule.flights) <= 64

@pytest.mark.parametrize("seed", SEED_DATA)
def test_trips_per_tail(seed):
    schedule = generate_schedule(seed)
    flight_counts = Counter([f.tail_id for f in schedule.flights])
    for  flight_count in flight_counts.values():
        assert flight_count in [4,6]

@pytest.mark.parametrize("seed", SEED_DATA)
def test_day_window(seed):
    schedule = generate_schedule(seed)
    for tail in schedule.tails:
        tail_rotation = rotation(schedule, tail.tail_id)
        start, end = tail_rotation[0], tail_rotation[-1]
        assert start.origin == tail.base and end.dest == tail.base
        assert start.std >= 360 and end.sta <= 1440

@pytest.mark.parametrize("seed", SEED_DATA)
def test_turns(seed):
    schedule = generate_schedule(seed)
    for tail in schedule.tails:
        window = ground_windows(schedule, tail.tail_id)
        for ground in window:
            if ground.airport == 'SAW' and ground.start != 0 and ground.end is not None:
                assert 45 <= ground.end - ground.start <= 120
            elif ground.airport != 'SAW' and ground.start != 0:
                assert ground.end - ground.start == 35
            else:
                # Only case left is the first and last flights of the day
                continue

@pytest.mark.parametrize("seed", SEED_DATA)
def test_pairs(seed):
    schedule = generate_schedule(seed)

    pairs = {f.pair_id: [] for f in schedule.flights}
    for flight in schedule.flights:
        pairs[flight.pair_id].append(flight)

    for pair_flights in pairs.values():
        assert len(pair_flights) == 2
        assert pair_flights[0].tail_id == pair_flights[1].tail_id
        assert pair_flights[0].dest == pair_flights[1].origin
        assert pair_flights[0].origin == "SAW"

@pytest.mark.parametrize("seed", SEED_DATA)
def test_flight_ids(seed):
    schedule = generate_schedule(seed)
    assert [f.flight_id for f in schedule.flights] == [f"OC{n}" for n in range(101, 101 + len(schedule.flights))]

@pytest.mark.parametrize("seed", SEED_DATA)
def test_baseline_validates_clean(seed):
    schedule = generate_schedule(seed)
    assert validate(schedule, None, PlannedDay(schedule=schedule, cancelled=[])) == []

@pytest.mark.parametrize("seed", SEED_DATA)
def test_json_dump_reload(seed, tmp_path):
    tmp_file = tmp_path / f"{seed}.json"
    schedule = generate_schedule(seed)
    write_json(schedule, tmp_file)
    reloaded_schedule = Schedule.model_validate(json.loads(tmp_file.read_text()))
    assert schedule == reloaded_schedule

@pytest.mark.parametrize("seed", SEED_DATA)
def test_committed_files_match(seed, tmp_path):
    tmp_file = tmp_path / f"sched-{seed:02d}.json"
    write_json(generate_schedule(seed), tmp_file)
    assert (DATA_DIR / f"sched-{seed:02d}.json").read_bytes() == tmp_file.read_bytes()
