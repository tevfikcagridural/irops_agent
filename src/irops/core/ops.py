from pydantic import BaseModel, Field
from typing import Literal, Annotated
from collections.abc import Sequence
from irops.core.plan import PlannedDay
from irops.world.models import Schedule, AOG, Flight
from irops.core.views import rotation
from irops.core.views import hhmm


REJECTION_CODES = {
    "UNKNOWN_FLIGHT":           "{0} is not in the schedule.",
    "FROZEN":	                "{0} departs {1}, before the decision time {2}, so it cannot be changed.",
    "CANCELLED":                "{0} is already cancelled.",
    "UNKNOWN_TAIL":             "{0} is not in the fleet.",
    "OFF_GRID":	                "{0}: new_std {1} is not on the 5-minute grid.",
    "BEFORE_STD":               "{0} cannot leave at {1}, before its original STD {2}.",
    "DIFFERENT_ORIGIN":         "Cannot swap {0} ({1}) and {2} ({3}): both flights must leave the same airport.",
    "SAME_TAIL":                "Cannot swap {0} and {1}: both are on {2}."
}


class Delay(BaseModel):
    op: Literal["delay"] = "delay"
    flight_id: str
    new_std: int


class Reassign(BaseModel):
    op: Literal["reassign"] = "reassign"
    flight_id: str
    to_tail: str


class Swap(BaseModel):
    op: Literal["swap"] = "swap"
    flight_a: str
    flight_b: str


class Cancel(BaseModel):
    op: Literal["cancel"] = "cancel"
    flight_id: str
    round_trip: bool = True   # also cancel the paired leg


Op = Annotated[Delay | Reassign | Swap | Cancel, Field(discriminator="op")]


class Rejected(BaseModel):
    index: int
    op: Op
    code: Literal["UNKNOWN_FLIGHT", "UNKNOWN_TAIL",
                  "FROZEN", "CANCELLED", "OFF_GRID",
                  "BEFORE_STD", "DIFFERENT_ORIGIN", "SAME_TAIL"]
    message: str


class ApplyResult(BaseModel):
    planned: PlannedDay
    rejected: list[Rejected]


def apply_ops(baseline: Schedule, aog: AOG | None, ops: Sequence[Op]) -> ApplyResult:
    """Apply the operations to the baseline, accounting for the optional AOG event,
    and return the resulting pland and rejected operations."""
    schedule = baseline.model_copy(deep=True)
    t0 = aog.start if aog else 0
    base_by_id = {f.flight_id: f for f in baseline.flights}
    flights = {f.flight_id: f for f in schedule.flights}
    cancelled = []
    rejected = []

    def _check_flights(
            flight_id: str,
            base_by_id: dict[str, Flight],
            t0: int,
            cancelled: list[str]
    ) -> tuple[str, str] | None:
        if not base_by_id.get(flight_id, None):
            code = "UNKNOWN_FLIGHT"
            return (code, REJECTION_CODES[code].format(flight_id))
        elif base_by_id[flight_id].std < t0:
            code = "FROZEN"
            return (code, REJECTION_CODES[code].format(flight_id, hhmm(base_by_id[flight_id].std), hhmm(t0)))
        elif flight_id in cancelled:
            code = "CANCELLED"
            return (code, REJECTION_CODES[code].format(flight_id))
        else:
            return (None, None)

    for i, op in enumerate(ops):
        match op:
            case Delay():
                fid = op.flight_id
                code, message = _check_flights(fid, base_by_id, t0, cancelled)

                if not code:
                    if op.new_std % 5 != 0:
                        code = "OFF_GRID"
                        message = REJECTION_CODES[code].format(
                            fid, hhmm(op.new_std))
                    elif op.new_std < base_by_id[fid].std:
                        code = "BEFORE_STD"
                        message = REJECTION_CODES[code].format(
                            fid, hhmm(op.new_std), hhmm(base_by_id[fid].std))

                if code:
                    rejected.append(
                        Rejected(index=i, op=op, code=code, message=message))
                else:
                    flights[fid].sta = op.new_std + \
                        base_by_id[fid].sta - base_by_id[fid].std
                    flights[fid].std = op.new_std

            case Reassign():
                fid = op.flight_id
                code, message = _check_flights(fid, base_by_id, t0, cancelled)

                if not code and op.to_tail not in [t.tail_id for t in baseline.tails]:
                    code = "UNKNOWN_TAIL"
                    message = REJECTION_CODES[code].format(op.to_tail)
                if code:
                    rejected.append(
                        Rejected(index=i, op=op, code=code, message=message))
                else:
                    flights[fid].tail_id = op.to_tail

            case Swap():

                code_a, message_a = _check_flights(
                    op.flight_a, base_by_id, t0, cancelled)
                code_b, message_b = _check_flights(
                    op.flight_b, base_by_id, t0, cancelled)

                if code_a:
                    rejected.append(
                        Rejected(index=i, op=op, code=code_a, message=message_a))
                elif code_b:
                    rejected.append(
                        Rejected(index=i, op=op, code=code_b, message=message_b))
                elif flights[op.flight_a].origin != flights[op.flight_b].origin:
                    code = "DIFFERENT_ORIGIN"
                    message = REJECTION_CODES[code].format(
                        op.flight_a, flights[op.flight_a].origin, op.flight_b, flights[op.flight_b].origin)
                    rejected.append(
                        Rejected(index=i, op=op, code=code, message=message))
                elif flights[op.flight_a].tail_id == flights[op.flight_b].tail_id:
                    code = "SAME_TAIL"
                    message = REJECTION_CODES[code].format(
                        op.flight_a, op.flight_b, flights[op.flight_a].tail_id)
                    rejected.append(
                        Rejected(index=i, op=op, code=code, message=message))
                else:
                    tail_a_flights = [f for f in flights.values(
                    ) if f.tail_id == flights[op.flight_a].tail_id]
                    tail_b_flights = [f for f in flights.values(
                    ) if f.tail_id == flights[op.flight_b].tail_id]

                    tail_a = flights[op.flight_a].tail_id
                    tail_b = flights[op.flight_b].tail_id

                    # Swap the given flights
                    flights[op.flight_a].tail_id = tail_b
                    flights[op.flight_b].tail_id = tail_a
                    # Swap the following flights
                    for f in tail_a_flights:
                        if f.std >= flights[op.flight_a].std:
                            flights[f.flight_id].tail_id = tail_b
                    for f in tail_b_flights:
                        if f.std >= flights[op.flight_b].std:
                            flights[f.flight_id].tail_id = tail_a

            case Cancel():

                code, message = _check_flights(
                    op.flight_id, base_by_id, t0, cancelled)
                checks = {"initial": (op.flight_id, code,
                                      message), "partner": (None, None, None)}

                if op.round_trip and checks["initial"][1] != 'UNKNOWN_FLIGHT':
                    for f in base_by_id.values():
                        if f.pair_id == base_by_id[op.flight_id].pair_id \
                                and f.flight_id != op.flight_id:
                            code, message = _check_flights(
                                f.flight_id, base_by_id, t0, cancelled)
                            checks["partner"] = (f.flight_id, code, message)

                if all(c[1] is None for c in checks.values()):
                    for vals in checks.values():
                        if vals[0]:
                            cancelled.append(vals[0])
                            flights.pop(vals[0])

                else:
                    for fid, code, message in checks.values():
                        if checks["initial"][1] is None and checks["partner"][1] == "FROZEN":
                            parther_flight = flights[checks["partner"][0]]
                            message = "{0} departs {1}, before the decision time {2}, so it can not be changed. Use round_trip=False to cancel only {3}".format(
                                parther_flight.flight_id, hhmm(parther_flight.std), hhmm(t0), op.flight_id)
                            rejected.append(
                                Rejected(index=i, op=op, code=checks["partner"][1], message=message))
                            break
                        elif code:
                            rejected.append(
                                Rejected(index=i, op=op, code=code, message=message))
                            break

    schedule.flights = list(flights.values())
    planned = PlannedDay(schedule=schedule, cancelled=sorted(cancelled))
    return ApplyResult(planned=planned, rejected=rejected)
