from irops.core.ops import apply_ops, Delay, Reassign, Swap, Cancel
from irops.core.views import on_ground_at, rotation, hhmm, parse_hhmm, ground_windows


def _draft(baseline, aog, log):
    applied = apply_ops(baseline, aog, log)
    assert applied.rejected == []
    return applied.planned

def get_situation(baseline, aog, log) -> str:
    """
    Shows time, the flights effected by the AOG and AOG's next flight
    """
    t0 = aog.start
    plan = _draft(baseline, aog, log)

    aog_tail_flights = [f for f in rotation(plan.schedule, aog.tail_id)]
    hit_lines = [
        f"{f.flight_id} {f.origin}-{f.dest} {hhmm(f.std)}-{hhmm(f.sta)}"
        for f in aog_tail_flights
        if aog.start <= f.std < aog.return_time
    ]

    currently_flying_tails = set(f.tail_id for f in plan.schedule.flights)
    airborne_tails = []
    for tail in currently_flying_tails:
         if not on_ground_at(schedule=plan.schedule, tail_id=tail, t=t0):
             airborne_tails.append(tail)

    airborne_lines = [
        f"{tail} airborne {f.flight_id} {f.origin}-{f.dest}, lands {f.dest} {hhmm(f.sta)}"
        for tail in airborne_tails
        for f in plan.schedule.flights
        if f.tail_id == tail and f.std <= t0 < f.sta
    ]

    for f in aog_tail_flights:
        if f.std >= t0:
            aog_next_flight = f"{f.flight_id} {f.origin}-{f.dest} {hhmm(f.std)}"
            break
        else:
            aog_next_flight = "no more flights"

    lines = [
        f"t0 {hhmm(aog.start)}",
        f"AOG {aog.tail_id} at {aog.airport}, out of service "
        f"{hhmm(aog.start)}-{hhmm(aog.return_time)}",
        f"Hit: {', '.join(hit_lines) if hit_lines else 'none'}",
        *airborne_lines,
        f"{aog.tail_id} on ground {aog.airport}, next {aog_next_flight}",
    ]

    return "\n".join(lines)

def get_rotations(baseline, aog, log, tails=None, from_time=None) -> str:
    """Gives the rotations for given tails(if none all tails of the fleet) from given time(if none then aog.start)"""

    if tails is None:
        tails = sorted(set(t.tail_id for t in baseline.tails))

    if from_time is None:
        from_time = aog.start
    else:
        try:
            from_time = parse_hhmm(from_time)
        except ValueError:
            return f"Cannot read time '{from_time}' use HH:MM or HH:MM+1."


    upcoming_flights = [f for f in baseline.flights if f.std >= from_time ]
    cancelled_flights = _draft(baseline, aog, log).cancelled
    tail_lines = []
    for t in tails:
        tail_flights = [f for f in upcoming_flights if f.tail_id == t]
        tail_string = t

        # Unknown tail given in tails param
        if t not in [t.tail_id for t in baseline.tails]:
            tail_string += f" not in the fleet"
            tail_lines.append(tail_string)
            break
        # There are no more flights left for this tail
        if t not in [f.tail_id for f in upcoming_flights]:
            tail_string += (f" (no flights from {hhmm(from_time)})")

        for f in tail_flights:
            tail_string += f" {f.flight_id} {f.origin}-{f.dest} {hhmm(f.std)}-{hhmm(f.sta)}"
            for op in log:
                match op:
                    case Delay():
                        if op.flight_id == f.flight_id:
                            delay_minutes = op.new_std - f.std
                            new_std = f.std + delay_minutes
                            new_sta = f.sta + delay_minutes
                            tail_string = tail_string.replace(
                                f"{hhmm(f.std)}-{hhmm(f.sta)}",
                                f"{hhmm(new_std)}-{hhmm(new_sta)}"
                                )
                            tail_string += f" +{delay_minutes}"

                    case Reassign():
                        if op.flight_id == f.flight_id:
                            tail_string.replace(f.tail_id, op.to_tail)
                            tail_string += " R"

                    # case Swap():
                    # Not implemented

                    case Cancel():
                        if f.flight_id in cancelled_flights:
                            tail_string += " X"

            tail_string += " |"
        tail_lines.append(tail_string[:-1].strip()) # Remove the '|' for the last flight

    return "\n".join(tail_lines)

def find_aircraft(baseline, aog, log, airport, earliest, latest) -> str:
    """Gives the available aircrafts for given airport and time window"""

    draft = _draft(baseline, aog, log)
    if airport not in [a.code for a in draft.schedule.airports]:
        return f"{airport} is not an operating airport."

    earliest_int = parse_hhmm(earliest)
    latest_int = parse_hhmm(latest)
    lines = []
    for tail in baseline.tails:
        windows = ground_windows(baseline, tail.tail_id)

        # Intended window
        for w in windows:
            if w.start <= latest_int and (w.end is None or w.end > earliest_int):
                if tail.tail_id == aog.tail_id and  w.airport == airport:
                    lines.append(f"{tail.tail_id} on ground {hhmm(w.start)}, no more flights (AOG tail, out of service until {hhmm(aog.return_time)})")
                elif w.airport == airport:
                    try:
                        next_flight = next(f for f in rotation(draft.schedule, tail.tail_id) if f.std >= earliest_int)
                        next_str = f"-{hhmm(w.end)}, next {next_flight.flight_id} {next_flight.origin}-{next_flight.dest} {hhmm(next_flight.std)  }"
                    except:
                        next_str = ", no more flights"

                    lines.append(f"{tail.tail_id} on ground {hhmm(w.start)}{next_str}")
            else:
                continue

    if not lines:
        return f"No aircraft on the ground at {airport} between {earliest} and {latest}."
    else:
        mtt = next(a.mtt for a in draft.schedule.airports if a.code == airport)
        lines.insert(0, f"At {airport} (MTT {mtt}) between {earliest} and {latest}:")

    return "\n".join(lines)
