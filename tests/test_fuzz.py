import random
import pytest
from irops.core.ops import apply_ops, Delay, Reassign, Swap, Cancel, REJECTION_CODES, Op
from irops.world.models import Scenario, Schedule
from irops.core.validator import validate
from irops.world.generate import DATA_DIR

def random_ops(rng, baseline) -> list[Op]:
    base_by_id = {f.flight_id: f for f in baseline.flights}
    ids = [f.flight_id for f in baseline.flights]
    tails = [t.tail_id for t in baseline.tails]
    ops = []
    n = rng.randint(1, 8)
    for i in range(n):
        kind = rng.choice(["delay", "reassign", "swap", "cancel"])
        fid = "OC999" if rng.random() < 0.1 else rng.choice(ids)

        if kind == 'delay':
            if fid == "OC999":
                new_std = rng.randrange(360, 1440, 5)
            else:
                new_std = base_by_id[fid].std + rng.randrange(-30, 245, 5)
                if rng.random() < 0.1: new_std += rng.randint(1, 4)
            ops.append(Delay(flight_id=fid, new_std=new_std))

        elif kind == "reassign":
            to_tail = "TC-SIM99" if rng.random() < 0.1 else rng.choice(tails)
            ops.append(Reassign(flight_id=fid, to_tail=to_tail))

        elif kind == "swap":
            if rng.random() < 0.7 and fid != "OC999":
                candidate = [f for f in ids if base_by_id[fid].origin == base_by_id[f].origin and f != fid]
                if candidate:
                    flight_b = rng.choice(candidate)
                else:
                    flight_b = rng.choice(ids)
            else:
                flight_b = rng.choice(ids)
            ops.append(Swap(flight_a=fid, flight_b=flight_b))

        elif kind == "cancel":
            round_trip = rng.random() < 0.7
            ops.append(Cancel(flight_id=fid, round_trip=round_trip))

    return ops

def test_random_ops_never_crash():
    import json

    with open(DATA_DIR / "sched-01.json", 'r') as f:
        schedule = Schedule.model_validate(json.loads(f.read()))

    scenarios = []
    for i in range(1, 11):
        with open(DATA_DIR / f"sched-01-aog-{i:02d}.json", "r") as f:
            scenarios.append(Scenario.model_validate(json.loads(f.read())))


    codes_seen = set()
    accepted = 0
    for seed in range(1000):
        aog = scenarios[seed % 10].aog
        rng = random.Random(seed)
        ops = random_ops(rng, baseline=schedule)
        applied = apply_ops(baseline=schedule, aog=aog, ops=ops)
        violations = validate(baseline=schedule, aog=aog, planned=applied.planned)
        for v in violations:
            assert v.code not in ["COVERAGE", "FROZEN", "EARLY"]

        for r in applied.rejected:
            codes_seen.add(r.code)

        accepted += len(ops) - len(applied.rejected)

    assert accepted > 1000
    assert codes_seen == set(REJECTION_CODES.keys())
