from irops.core.ops import apply_ops
from irops.core.views import on_ground_at, rotation, hhmm, parse_hhmm, ground_windows


def _draft(baseline, aog, log):
    applied = apply_ops(baseline, aog, log)
    assert applied.rejected == []
    return applied.planned


def _time_parse(time):
    try:
        return parse_hhmm(time)
    except ValueError:
        return f"Cannot read time '{time}' use HH:MM or HH:MM+1."


def get_situation(baseline, aog, log) -> str:
    """
    Shows time, current status of all tails
    """
    t0 = aog.start
    draft = _draft(baseline, aog, log)

    aog_tail_flights = [f for f in rotation(draft.schedule, aog.tail_id)]
    hit_lines = [
        f"{f.flight_id} {f.origin}-{f.dest} {hhmm(f.std)}-{hhmm(f.sta)}"
        for f in aog_tail_flights
        if aog.start <= f.std < aog.return_time
    ]

    tails = sorted(set(f.tail_id for f in draft.schedule.tails))

    tail_lines = []
    for tail in tails:
        related_flight = next(f for f in rotation(
            draft.schedule, tail) if f.sta > t0)

        # No more flights
        if not related_flight:
            tail_lines.append(
                f"{tail} on ground (no flights from {aog.start})")

        else:
            _flight_id = related_flight.flight_id
            _origin = related_flight.origin
            _dest = related_flight.dest
            _std = hhmm(related_flight.std)
            _sta = hhmm(related_flight.sta)

            # Airborne
            if related_flight.std <= t0 < related_flight.sta:
                tail_lines.append(
                    f"{tail} airborne {_flight_id} {_origin}-{_dest}, lands {_dest} {_sta}")
            # On ground
            else:
                tail_lines.append(
                    f"{tail} on ground {_origin}, next {_flight_id} {_origin}-{_dest} {_std}")

    lines = [
        f"t0 {hhmm(aog.start)}",
        f"AOG {aog.tail_id} at {aog.airport}, out of service "
        f"{hhmm(aog.start)}-{hhmm(aog.return_time)}",
        f"Hit: {', '.join(hit_lines) if hit_lines else 'none'}",
        *tail_lines
    ]

    return "\n".join(lines)


def get_rotations(baseline, aog, log, tails=None, from_time=None) -> str:
    """Gives the rotations for given tails(if none all tails of the fleet) from given time(if none then aog.start)"""

    if tails is None:
        tails = sorted(set(t.tail_id for t in baseline.tails))

    if from_time is None:
        from_time_int = aog.start
        from_time = hhmm(aog.start)
    else:
        from_time_int = _time_parse(from_time)
        if isinstance(from_time_int, str):
            return from_time_int

    base_by_id = {f.flight_id: f for f in baseline.flights}
    draft = _draft(baseline, aog, log)

    tail_lines = []
    for t in tails:
        if t not in [t.tail_id for t in draft.schedule.tails]:
            tail_lines.append(f"{t} not in the fleet")
            continue
        upcoming_flights = [f for f in rotation(
            draft.schedule, t) if f.std >= from_time_int]
        flight_line = []
        for f in upcoming_flights:
            flight_string = f" {f.flight_id} {f.origin}-{f.dest} {hhmm(f.std)}-{hhmm(f.sta)}"
            # Delayed
            if f.std > base_by_id[f.flight_id].std:
                flight_line.append(
                    (f.std, flight_string + f" +{f.std - base_by_id[f.flight_id].std}"))
            # Reassigned
            elif f.tail_id != base_by_id[f.flight_id].tail_id:
                flight_line.append((f.std, flight_string + f" R"))
            # Neither
            else:
                flight_line.append((f.std, flight_string))
        # Cancelled
        for c in draft.cancelled:
            flight = base_by_id[c]
            if base_by_id[c].tail_id == t and base_by_id[c].std >= from_time_int:
                flight_line.append(
                    (base_by_id[c].std, f" {flight.flight_id} {flight.origin}-{flight.dest} {hhmm(flight.std)}-{hhmm(flight.sta)} X"))

        if not flight_line:
            t += f" (no flights from {from_time})"
        else:
            flight_line.sort(key=lambda x: x[0])
            t += " |".join(f[1] for f in flight_line)
        tail_lines.append(t)

    return "\n".join(tail_lines)


def find_aircraft(baseline, aog, log, airport, earliest, latest) -> str:
    """Gives the  available aircrafts for given airport and given time limits"""

    if airport not in [a.code for a in baseline.airports]:
        return f"{airport} is not an operating airport."

    draft = _draft(baseline, aog, log)

    earliest_int = parse_hhmm(earliest)
    if isinstance(earliest_int, str):
        return earliest_int
    latest_int = parse_hhmm(latest)
    if isinstance(latest_int, str):
        return latest_int

    tail_lines = []
    draft.schedule.tails.sort(key=lambda x: x.tail_id)
    for tail in draft.schedule.tails:
        for window in ground_windows(draft.schedule, tail.tail_id):
            line_string = f"{tail.tail_id} on ground from {hhmm(window.start)}"
            if window.airport != airport:
                continue
            if not (window.start <= latest_int and (window.end is None or window.end > earliest_int)):
                continue

            next_flight = next((f for f in rotation(
                draft.schedule, tail.tail_id) if f.std == window.end), None)
            if next_flight:
                line_string = line_string.replace("from ", "")
                line_string += f"-{hhmm(window.end)}, next {next_flight.flight_id} {next_flight.origin}-{next_flight.dest} {hhmm(next_flight.std)}"
            else:
                line_string += f", no more flights"

            if tail.tail_id == aog.tail_id and window.start < aog.return_time:
                if airport != aog.airport:
                    continue
                else:
                    line_string += f" (AOG tail, out of service until {hhmm(aog.return_time)})"

            tail_lines.append(line_string)

    if not tail_lines:
        return f"No aircraft on the ground at {airport} between {earliest} and {latest}."
    else:
        mtt = next(a.mtt for a in draft.schedule.airports if a.code == airport)
        lines = [
            f"At {airport} (MTT {mtt}) between {earliest} and {latest}:",
            *tail_lines
        ]

    return "\n".join(lines)
