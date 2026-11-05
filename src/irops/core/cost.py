from pydantic import BaseModel
from irops.world.models import Schedule
from irops.core.plan import PlannedDay
from irops.core.views import ground_windows

WEIGHT_DELAY = 1
WEIGHT_CANCEL = 300
WEIGHT_REASSIGN = 10
WEIGHT_MISPOS = 600


class Cost(BaseModel):
    delay_minutes: int
    cancelled: int
    reassigned: int
    mispositioned: list[str]  # sorted tail ids
    total: int


def score(baseline: Schedule, planned: PlannedDay) -> Cost:
    """Calculate the cost of the plan relative to the baseline."""
    base_by_id = {f.flight_id: f for f in baseline.flights}
    plan_by_id = {f.flight_id: f for f in planned.schedule.flights}

    delays = []
    for fid, f in plan_by_id.items():
        if fid not in base_by_id.keys():
            continue
        delays.append(max(0, f.sta - base_by_id[fid].sta))

    cancelled = len(planned.cancelled)

    reassigned = 0
    for fid, f in plan_by_id.items():
        if fid not in base_by_id.keys():
            continue
        if f.tail_id != base_by_id[fid].tail_id:
            reassigned += 1

    misposition_count = 0
    mispositioned_tails = []
    for tail in planned.schedule.tails:
        if tail not in baseline.tails:
            continue
        tail_base = next(
            t for t in baseline.tails if t.tail_id == tail.tail_id).base
        planned_last_position = ground_windows(
            planned.schedule, tail.tail_id)[-1].airport
        if tail_base != planned_last_position:
            mispositioned_tails.append(tail.tail_id)
            misposition_count += 1

    delay_cost = sum(delays) * WEIGHT_DELAY
    cancel_cost = cancelled * WEIGHT_CANCEL
    reassign_cost = reassigned * WEIGHT_REASSIGN
    misposition_cost = misposition_count * WEIGHT_MISPOS

    return Cost(
        delay_minutes=sum(delays),
        cancelled=cancelled,
        reassigned=reassigned,
        mispositioned=sorted(mispositioned_tails),
        total=delay_cost + cancel_cost + reassign_cost + misposition_cost,
    )
