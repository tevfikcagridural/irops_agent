from pydantic import BaseModel, ValidationError
from typing import Literal
from irops.world.models import Schedule, AOG
from irops.core.views import block_time
from irops.core.plan import PlannedDay
from irops.core.views import rotation
from collections import Counter


class Violation(BaseModel):
    code: Literal["CONTINUITY", "TURN", "AOG", "COVERAGE",
                  "FROZEN", "EARLY", "DELAY_CAP", "CONSISTENCY"]
    tail_id: str | None
    flight_ids: list[str]
    message: str


RULE_ORDER = ["CONTINUITY", "TURN", "AOG", "COVERAGE",
              "FROZEN", "EARLY", "DELAY_CAP", "CONSISTENCY"]


def _continuity(planned):
    """A continuity violation occurs when a tail's first flight does not depart
    from it's base, or a later flight does not depart from the previous flight's destination"""
    violations = []
    for tail in planned.schedule.tails:
        flights = rotation(planned.schedule, tail.tail_id)
        base = tail.base
        for i, flight in enumerate(flights):
            curr = flight
            if i == 0 and flight.origin != base:
                violations.append(
                    Violation(
                        code="CONTINUITY",
                        tail_id=tail.tail_id,
                        flight_ids=[flights[0].flight_id],
                        message=f"For {tail.tail_id} origin is {flights[0].origin} instead it should be {base}"
                    )
                )
            elif i >= 1:
                prev = flights[i-1]
                if curr.origin != prev.dest:
                    violations.append(
                        Violation(
                            code="CONTINUITY",
                            tail_id=tail.tail_id,
                            flight_ids=[prev.flight_id, curr.flight_id],
                            message=f"Consecutive flights's {prev.flight_id} and {curr.flight_id} origin {prev.dest} does not match with {curr.origin} dest"
                        )
                    )
            else:
                continue
    return violations


def _turn(planned):
    """A turn-time violation occurs when the interval between consecutive flights is less than
    the minimum turn time (MTT) at the previous flight's destination."""
    violations = []
    for tail in planned.schedule.tails:
        flights = rotation(planned.schedule, tail.tail_id)
        for i, flight in enumerate(flights):
            if i == 0:
                continue
            curr = flight
            prev = flights[i-1]
            mtt = [
                ad.mtt for ad in planned.schedule.airports if ad.code == prev.dest][0]
            if curr.std - prev.sta < mtt:
                violations.append(
                    Violation(
                        code='TURN',
                        tail_id=tail.tail_id,
                        flight_ids=[prev.flight_id, curr.flight_id],
                        message=f"Consecutive flights's minimum turn time does not match for the aircraft {flight.tail_id} for flight ids {curr.flight_id} and {prev.flight_id}"
                    )
                )
    return violations


def _aog(aog, planned):
    """An AOG violation occurs when a flight departs during
    the aog interval [start, return_time).
    """
    violations = []
    if aog:
        flights = rotation(planned.schedule, aog.tail_id)
        for flight in flights:
            if aog.start <= flight.std < aog.return_time:
                violations.append(
                    Violation(
                        code="AOG",
                        tail_id=aog.tail_id,
                        flight_ids=[flight.flight_id],
                        message=f"For flight {flight.flight_id} departure does not lay between aog start {aog.start} and aog return {aog.return_time}"
                    )
                )

    return violations


def _coverage(baseline, planned):
    """A coverage violation occurs when a planned flight_id is absent from
    the baseline, appears more than once in the plan, or a baseline flight is
    neither scheduled nor cancelled."""
    violations = []
    baseline_ids = Counter([bf.flight_id for bf in baseline.flights])
    planned_ids = Counter(
        [pf.flight_id for pf in planned.schedule.flights] + planned.cancelled)
    for id in sorted(set(baseline_ids) | set(planned_ids)):
        n = planned_ids[id]
        if id not in baseline_ids:
            violations.append(
                Violation(
                    code='COVERAGE',
                    tail_id=None,
                    flight_ids=[id],
                    message=f"Flight ids {id} are not in the baseline"
                )
            )
        elif n == 0:
            violations.append(
                Violation(
                    code='COVERAGE',
                    tail_id=None,
                    flight_ids=[id],
                    message=f"Flight ids {id} missing in the new plan"
                )
            )
        elif n > 1:
            violations.append(
                Violation(
                    code="COVERAGE",
                    tail_id=None,
                    flight_ids=[id],
                    message=f"Flight ids {id} are duplicated. Either operated and cancelled or listed twice"
                )
            )

    return violations


def _frozen(baseline, planned, aog):
    """When an AOG event is provided, a frozen-flight violation occurs if the plan
    omits or changes a flight with whose baseline departure time is before the AOG start time."""
    violations = []
    if aog:
        t0 = aog.start
        past_flights = [f for f in baseline.flights if f.std < t0]
        for past_flight in past_flights:
            planned_flight = [
                f for f in planned.schedule.flights if f.flight_id == past_flight.flight_id]
            if not planned_flight:
                violations.append(
                    Violation(
                        code='FROZEN',
                        tail_id=past_flight.tail_id,
                        flight_ids=[past_flight.flight_id],
                        message=f"Flight with id {past_flight.flight_id} is already completed and new plan proposes change on it"
                    )
                )
            else:
                planned_flight = planned_flight[0]
                tail_changed = planned_flight.tail_id != past_flight.tail_id
                std_changed = planned_flight.std != past_flight.std
                sta_changed = planned_flight.sta != past_flight.sta
                if tail_changed or std_changed or sta_changed:
                    violations.append(
                        Violation(
                            code='FROZEN',
                            tail_id=past_flight.tail_id,
                            flight_ids=[past_flight.flight_id],
                            message=f"Flight with id {past_flight.flight_id} is already completed and new plan proposes change on it"
                        )
                    )

    return violations


def _early(baseline, planned):
    """An early-departure violation occurs when the plan schedules a flight to depart before its baseline departure time."""
    violations = []

    base_by_id = {f.flight_id: f for f in baseline.flights}
    planned_flights = planned.schedule.flights

    for pf in planned_flights:
        if pf.flight_id not in base_by_id.keys():
            continue
        if pf.std < base_by_id[pf.flight_id].std:
            violations.append(
                Violation(
                    code='EARLY',
                    tail_id=pf.tail_id,
                    flight_ids=[pf.flight_id],
                    message=f"The plan propses an early take off for flight {pf.flight_id}"
                )
            )

    return violations


def _delay_cap(baseline, planned):
    """A delay-cap violation occurs when a flight's planned departure is
    more than 180 minutes later than its baseline departure time."""
    violations = []
    base_by_id = {f.flight_id: f for f in baseline.flights}
    planned_flights = planned.schedule.flights
    for pf in planned_flights:
        if pf.flight_id not in base_by_id.keys():
            continue
        if pf.std - base_by_id[pf.flight_id].std > 180:
            violations.append(
                Violation(
                    code='DELAY_CAP',
                    tail_id=pf.tail_id,
                    flight_ids=[pf.flight_id],
                    message=f"The plan proposes out of limit delay for flight {pf.flight_id}"
                )
            )

    return violations


def _consistency(planned):
    """A consistency violation occurs when a flight's scheduled durations does not match
    the airport's block time or block-time validation raises a ValueError.
    """
    violations = []
    for flight in planned.schedule.flights:
        try:
            if not flight.sta == flight.std + block_time(planned.schedule, flight):
                violations.append(
                    Violation(
                        code='CONSISTENCY',
                        tail_id=flight.tail_id,
                        flight_ids=[flight.flight_id],
                        message=f"Block time for flight {flight.flight_id} is out of defined block time"
                    )
                )
        except ValueError as e:
            violations.append(
                Violation(
                    code='CONSISTENCY',
                    tail_id=flight.tail_id,
                    flight_ids=[flight.flight_id],
                    message=str(e)
                )
            )

    return violations


def validate(baseline: Schedule, aog: AOG | None, planned: PlannedDay) -> list[Violation]:
    """Run all the validation rules and return the detected violations in RULE_ORDER"""

    violations = []
    violations.extend(_continuity(planned))
    violations.extend(_turn(planned))
    violations.extend(_aog(aog, planned))
    violations.extend(_coverage(baseline, planned))
    violations.extend(_frozen(baseline, planned, aog))
    violations.extend(_early(baseline, planned))
    violations.extend(_delay_cap(baseline, planned))
    violations.extend(_consistency(planned))

    if violations:
        violations.sort(
            key=lambda v: (RULE_ORDER.index(v.code),
                           v.tail_id or "", v.flight_ids)
        )

    return violations
