from irops.core.ops import Cancel, Delay
from irops.core.ops import Op
from irops.core.views import rotation

def _cancel_leg(rotation, flight, cancelled: set[str]) -> Cancel:

    partner_leg = next(f for f in rotation if f.pair_id == flight.pair_id and f.flight_id != flight.flight_id)

    if partner_leg.std > flight.std:
        cancelled.add(flight.flight_id)
        cancelled.add(partner_leg.flight_id)
        return Cancel(flight_id=flight.flight_id, round_trip=True)
    else:
        cancelled.add(flight.flight_id)
        return Cancel(flight_id=flight.flight_id, round_trip=False)



def b1_propagate(baseline, aog) -> list[Op]:
    loc = aog.airport
    ready = aog.return_time
    mtt_by_airport = {a.code: a.mtt for a in baseline.airports}
    flights = rotation(baseline, aog.tail_id)
    cancelled = set()
    ops = []
    for f in flights:
        if f.std < aog.start or f.flight_id in cancelled:
            continue
        elif f.origin != loc:
            ops.append(_cancel_leg(flights, f, cancelled))
            continue

        new_std = max(f.std, ready)
        if new_std - f.std > 180:
            ops.append(_cancel_leg(flights, f, cancelled))
            continue
        elif new_std != f.std:
            ops.append(Delay(flight_id=f.flight_id, new_std=new_std))
        loc = f.dest
        ready = new_std + (f.sta - f.std) + mtt_by_airport[f.dest]

    return ops

def b2_cancel(baseline, aog) -> list[Op]:
    loc = aog.airport
    ready = aog.return_time
    mtt_by_airport = {a.code: a.mtt for a in baseline.airports}
    flights = rotation(baseline, aog.tail_id)
    cancelled = set()
    ops = []
    for f in flights:
        if f.std < aog.start or f.flight_id in cancelled:
            continue
        elif f.std < aog.return_time or f.origin != loc or f.std < ready:
            ops.append(_cancel_leg(flights, f, cancelled))
        else:
            loc = f.dest
            ready = f.sta + mtt_by_airport[f.dest]

    return ops
