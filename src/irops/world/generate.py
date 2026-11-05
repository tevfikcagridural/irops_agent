from pydantic import BaseModel
from irops.world.models import Airport, Tail, Schedule, Flight, AOG, Scenario
from irops.core.views import rotation
import random
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data" / "scenarios"

AIRPORTS = [
    Airport(code="SAW", role="hub", block_time=None, mtt=45),
    Airport(code="ESB", role="spoke", block_time=70, mtt=35),
    Airport(code="ADB", role="spoke", block_time=75, mtt=35),
    Airport(code="AYT", role="spoke", block_time=80, mtt=35),
    Airport(code="BJV", role="spoke", block_time=75, mtt=35),
    Airport(code="GZT", role="spoke", block_time=105, mtt=35),
    Airport(code="TZX", role="spoke", block_time=110, mtt=35),
    Airport(code="DIY", role="spoke", block_time=115, mtt=35)
]
TAIL_IDS = [f"TC-SIM{i:02d}" for i in range(1, 13)]
TAILS = [Tail(tail_id=id) for id in TAIL_IDS]
STRATA = {
    "hub-short": ("hub", 60, 125),
    "hub-medium": ("hub", 125, 305),
    "hub-long": ("hub", 305, 605),
    "spoke-short": ("spoke", 60, 125),
    "spoke-medium": ("spoke", 125, 305),
    "spoke-long": ("spoke", 305, 605)
}
SPLIT_COUNTS = {
    "hub-short": (2, 6),
    "hub-medium": (2, 7),
    "hub-long": (1, 7),
    "spoke-short": (2, 6),
    "spoke-medium": (2, 7),
    "spoke-long": (1, 7)
}
LATEST_RETURN = 1320  # 22:00


def generate_schedule(seed: int) -> Schedule:
    """Generate a schedule using given random seed."""
    rng = random.Random(seed)

    spokes = [a.model_copy() for a in AIRPORTS if a.role == "spoke"]
    block = {a.code: a.block_time for a in AIRPORTS if a.code != "SAW"}

    n_three = rng.randint(4, 8)
    three_set = set(rng.sample(TAIL_IDS, n_three))

    legs = []
    for tail_id in TAIL_IDS:
        n_trips = 3 if tail_id in three_set else 2
        trip_spokes = [rng.choice(spokes) for i in range(n_trips)]
        hub_turns = [rng.randrange(45, 125, 5) for i in range(n_trips - 1)]

        length = sum(
            [2 * spoke.block_time + 35 for spoke in trip_spokes]) + sum(hub_turns)
        t = rng.randrange(360, 1440 - length + 1, 5)

        for i, s in enumerate(trip_spokes):

            # Outbound
            origin = "SAW"
            dest = s.code
            std = t
            sta = t + block[s.code]
            legs.append(
                {
                    "tail_id": tail_id,
                    "origin": origin,
                    "dest": dest,
                    "std": std,
                    "sta": sta,
                    "trip_key": (tail_id, i)
                }
            )
            t = sta

            # Inbound
            t += 35
            origin = s.code
            dest = "SAW"
            std = t
            sta = t + block[s.code]
            legs.append(
                {
                    "tail_id": tail_id,
                    "origin": origin,
                    "dest": dest,
                    "std": std,
                    "sta": sta,
                    "trip_key": (tail_id, i)
                }
            )
            t = sta

            if i < len(trip_spokes) - 1:
                t += hub_turns[i]

    legs.sort(key=lambda l: (l["tail_id"], l["std"]))
    pair_ids = {}
    flights = []
    i = 0
    for n, leg in enumerate(legs, 101):
        if leg["trip_key"] in pair_ids:
            # Consecutive flight
            pair_id = pair_ids[leg["trip_key"]]
        else:
            # New flight
            i += 1
            pair_id = f"P{i}"
            pair_ids[leg["trip_key"]] = pair_id

        flight_id = f"OC{n}"
        flights.append(
            Flight(
                flight_id=flight_id,
                pair_id=pair_id,
                tail_id=leg["tail_id"],
                origin=leg["origin"],
                dest=leg["dest"],
                std=leg["std"],
                sta=leg["sta"]
            )
        )

    return Schedule(
        schedule_id=f"sched-{seed:02d}",
        seed=seed,
        airports=[a.model_copy() for a in AIRPORTS],
        tails=[t.model_copy() for t in TAILS],
        flights=flights
    )


def write_json(model: BaseModel, path: Path):
    path.write_text(json.dumps(model.model_dump(),
                    sort_keys=True, indent=2) + "\n", encoding="utf-8")


def make_aog(schedule, stratum, rng, used):
    """Cenerate and AOG event for the given schedule and stratum."""
    candidates = []
    location, lo, hi = STRATA[stratum]

    for tail in schedule.tails:
        tail_flights = rotation(schedule, tail.tail_id)
        for i, flight in enumerate(tail_flights[:-1]):
            if flight.flight_id in used:
                continue

            if location == "hub" and flight.dest == "SAW":
                candidates.append((flight, tail_flights[i + 1]))
            elif location == "spoke" and flight.dest != "SAW":
                candidates.append((flight, tail_flights[i + 1]))

    for i in range(100):
        d = rng.randrange(lo, hi, 5)
        valid = []

        for flight, next_flight in candidates:
            if next_flight.std < flight.sta + d and flight.sta + d <= LATEST_RETURN:
                valid.append(flight)

        if valid:
            f = rng.choice(valid)
            used.add(f.flight_id)
            return AOG(tail_id=f.tail_id, airport=f.dest, start=f.sta, return_time=f.sta + d)

    raise RuntimeError(
        f"No valid candidates found for {schedule.schedule_id} {stratum}")


def generate_scenarios(schedules: list[Schedule]) -> list[Scenario]:
    """Generate scenarios for the given schedules."""
    slots = []
    for k, v in SPLIT_COUNTS.items():
        slots.extend([(k, "dev") for _ in range(v[0])])
        slots.extend([(k, "test") for _ in range(v[1])])

    deal = {s.schedule_id: [] for s in schedules}
    for i, slot in enumerate(slots):
        deal[schedules[i % len(schedules)].schedule_id].append(slot)
    scenarios = []
    for schedule in schedules:
        index = 1
        used = set()
        for stratum, split in deal[schedule.schedule_id]:
            rng = random.Random(schedule.seed * 100 + index)
            aog = make_aog(schedule, stratum, rng, used)
            scenario_id = f"{schedule.schedule_id}-aog-{index:02d}"
            scenarios.append(
                Scenario(
                    scenario_id=scenario_id,
                    schedule_id=schedule.schedule_id,
                    aog=aog,
                    stratum=stratum,
                    split=split
                )
            )
            index += 1

    scenarios.sort(key=lambda sc: sc.scenario_id)
    return scenarios


def main():
    schedules = []
    for seed in range(1, 6):
        schedule = generate_schedule(seed)
        write_json(schedule, DATA_DIR / f"{schedule.schedule_id}.json")
        schedules.append(schedule)

    scenarios = generate_scenarios(schedules)
    for sc in scenarios:
        write_json(sc, DATA_DIR / f"{sc.scenario_id}.json")


if __name__ == "__main__":
    main()
