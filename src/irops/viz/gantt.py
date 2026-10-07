import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from irops.core.plan import PlannedDay
from irops.world.models import Schedule

def classify(baseline: Schedule, planned: PlannedDay) -> dict[str, str]:
    classified = {}
    planned_flights = {f.flight_id: f for f in planned.schedule.flights}
    for flight in baseline.flights:
        if flight.flight_id in planned.cancelled:
            classified[flight.flight_id] = "cancelled"
        elif planned_flights[flight.flight_id].tail_id != flight.tail_id:
            classified[flight.flight_id] = "reassigned"
        elif planned_flights[flight.flight_id].std > flight.std:
            classified[flight.flight_id] = "delayed"
        else:
            classified[flight.flight_id] = "unchanged"
    return classified

COLORS = {
    "unchanged": {"c": "tab:grey"},
    "delayed": {"c": "tab:orange"},
    "reassigned": {"c": "tab:blue"},
    "cancelled": {"c": "w", "edgecolor":"tab:red", "hatch":"///"}
}

AOG_SHADE = {"c":"tab:red", "alpha":0.15}

def draw_day(ax, baseline, planned, aog, title):
    def minutes_to_time(x, pos):
        hours = int((x // 60) % 24)  # Modulo 24 handles values over 1440 (midnight rollover)
        minutes = int(x % 60)
        return f"{hours:02d}:{minutes:02d}"
    formatter = FuncFormatter(minutes_to_time)
    statuses = classify(baseline, planned)
    tail_ids = [t.tail_id for t in baseline.tails]
    planned_filghts_by_tail_id = {tid: [f for f in planned.schedule.flights if f.tail_id == tid] for tid in tail_ids}
    baseline_flight_by_flight_id = {f.flight_id: f for f in baseline.flights}
    for y, tid in enumerate(tail_ids):
        flights = planned_filghts_by_tail_id[tid]

        for flight in flights:
            if flight.flight_id in planned.cancelled:
                flight = baseline_flight_by_flight_id[flight.flight_id]

            status = statuses[flight.flight_id]

            rect = ax.barh(y, flight.sta - flight.std, left=flight.std,
                            color=COLORS[status]["c"],
                            edgecolor=COLORS[status].get("edgecolor", None),
                            hatch=COLORS[status].get("hatch", None))
            if aog:
                if flight.tail_id == aog.tail_id:
                    ax.barh(y, aog.return_time - aog.start, left=aog.start,
                        color=AOG_SHADE["c"], alpha=AOG_SHADE["alpha"])

            ax.bar_label(rect, [flight.flight_id], label_type='center')

        ax.set_yticks(range(len(tail_ids)), tail_ids)
        ax.xaxis.set_major_formatter(formatter)
        ax.set_title(title)


def render(baseline, aog, planned, path):

    fig, (top, bottom) = plt.subplots(2, 1, sharex=True, figsize=(14,10))
    draw_day(top, baseline, PlannedDay(schedule=baseline, cancelled=[]), aog=aog, title='Before')
    draw_day(bottom, baseline, planned, aog=aog, title='After')

    fig.savefig(path / "scenario.png", dpi=100, metadata={"Software": None})
    plt.close(fig)
