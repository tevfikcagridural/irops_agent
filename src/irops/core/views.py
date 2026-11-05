from pydantic import BaseModel
from irops.world.models import Flight
import re


def block_time(schedule, flight) -> int:
    """Return the block time for the given flight using
    the schedule's airport data. Raise ValueError if no hub
    is defined, the origin and destination are the same,
    neither endpoint is hub, or no block time is available
    """

    airports = schedule.airports
    hub_code = next((ad.code for ad in airports if ad.role == "hub"), None)

    if not hub_code:
        raise ValueError("No hub found in schedule")

    origin = flight.origin
    dest = flight.dest

    if origin == dest:
        raise ValueError("Origin and destination cannot be the same")

    if origin != hub_code and dest != hub_code:
        raise ValueError("One endpoint must be hub")

    non_hub = origin if dest == hub_code else dest

    time = next(ad.block_time for ad in airports if ad.code == non_hub)

    if not time:
        raise ValueError("Invalid block time")

    return time


class GroundWindow(BaseModel):
    airport: str
    start: int
    end: int | None


def rotation(schedule, tail_id) -> list[Flight]:
    """Return the given tail's flights, sorted by scheduled departure time.
    Raise ValueError if the tail is not in the fleet."""

    flights = [flight for flight in schedule.flights if flight.tail_id == tail_id]
    fleet = [tail.tail_id for tail in schedule.tails]
    if tail_id not in fleet:
        raise ValueError(f"Tail ID: {tail_id} is not in fleet")
    else:
        flights.sort(key=lambda flight: flight.std)
    return flights


def ground_windows(schedule, tail_id) -> list[GroundWindow]:
    """Return the consecutive ground windows for the given tail"""

    flights = rotation(schedule, tail_id)
    windows = []

    base = next(tail.base for tail in schedule.tails if tail.tail_id == tail_id)
    if not flights:
        windows.append(GroundWindow(airport=base, start=0, end=None))
    else:
        windows.append(GroundWindow(airport=base, start=0, end=flights[0].std))
        for i, flight in enumerate(flights):
            airport = flight.dest
            start = flight.sta
            if i + 1 < len(flights):
                end = flights[i+1].std
            else:
                end = None

            windows.append(GroundWindow(airport=airport, start=start, end=end))

    return windows


def on_ground_at(schedule, tail_id, t) -> str | None:
    """Return the airport where the given tail is on the ground at time t or None if it is in flight."""

    ground_window = ground_windows(schedule, tail_id)

    for ground in ground_window:
        if ground.start <= t and (ground.end is None or t < ground.end):
            return ground.airport

    return None


def hhmm(t: int) -> str:
    """Format a minute offset as HH:MM, appending +1 for times on the following day."""
    hhmm = f"{(t // 60) % 24:02d}:{t % 60:02d}"
    if t >= 1440:
        hhmm = hhmm + "+1"

    return hhmm


def parse_hhmm(s: str) -> int:
    """Parse atime in HH:MM or HH:MM+1 format and return its minute offset from midnight."""
    pattern = r'(?:[01][0-9]|2[0-3]):[0-5][0-9](?:\+1)?'
    if not re.fullmatch(pattern, s):
        raise ValueError

    values = re.split(r':|\+', s)
    hours = int(values[0])
    if len(values) == 3:
        hours += 24
    minutes = int(values[1])

    return hours * 60 + minutes
