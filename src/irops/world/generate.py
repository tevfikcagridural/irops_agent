from pydantic import BaseModel
from irops.world.models import Airport, Tail, Schedule, Flight
import random

def generate_schedule(seed: int) -> Schedule:
    rng = random.Random(seed)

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
    tail_ids = [f"TC-SIM{i:02d}" for i in range(1, 13)]
    TAILS = [Tail(tail_id=id) for id in tail_ids]
    spokes  = [a for a in AIRPORTS if a.role == "spoke"]
    block = {a.code: a.block_time for a in AIRPORTS}

    n_three = rng.randint(4,8)
    three_set = rng.sample(tail_ids, n_three)

    legs = []
    for tail_id in tail_ids:
        n_trips = 3 if tail_id in three_set else 2
        trip_spokes = [rng.choice(spokes) for i in range(n_trips)]
        hub_turns = [rng.randrange(45, 125, 5) for i in range(n_trips - 1)]

        length = sum([2 * spoke.block_time + 35 for spoke in trip_spokes]) + sum(hub_turns)
        t = rng.randrange(360, 1440 - length + 1, 5)

        for i, s in enumerate(trip_spokes):

            # Outbound
            origin = "SAW"
            dest = s.code
            std = t
            sta = t + s.block_time
            legs.append(
                {
                    "tail_id":tail_id,
                    "origin":origin,
                    "dest":dest,
                    "std":std,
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
            sta = t + s.block_time
            legs.append(
                {
                    "tail_id":tail_id,
                    "origin":origin,
                    "dest":dest,
                    "std":std,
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
        if pair_ids.get(leg["trip_key"], None):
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
        airports=AIRPORTS,
        tails=TAILS,
        flights=flights
    )
