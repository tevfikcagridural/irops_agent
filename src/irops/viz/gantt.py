from irops.world.models import AOG, Schedule
from irops.core.plan import PlannedDay
from matplotlib.ticker import FuncFormatter, MultipleLocator
from matplotlib.axes import Axes
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib

matplotlib.use("Agg")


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
    "cancelled": {"c": "w", "edgecolor": "tab:red", "hatch": "///"},
}

AOG_SHADE = {"c": "tab:red", "alpha": 0.15}


def draw_day(ax: Axes, baseline: Schedule, planned: PlannedDay, aog: AOG, title: str):

    def minutes_to_time(x, pos):
        hours = int((x // 60) % 24)
        minutes = int(x % 60)
        return f"{hours:02d}:{minutes:02d}"

    formatter = FuncFormatter(minutes_to_time)

    statuses = classify(baseline, planned)
    tail_ids = [t.tail_id for t in planned.schedule.tails]

    baseline_by_tid = {
        tid: [f for f in baseline.flights if f.tail_id == tid] for tid in tail_ids
    }
    planned_by_fid = {f.flight_id: f for f in planned.schedule.flights}
    baseline_by_fid = {f.flight_id: f for f in baseline.flights}

    for tid in tail_ids:
        flights = baseline_by_tid[tid]

        for f in flights:
            status = statuses[f.flight_id]
            if f.flight_id in planned.cancelled:
                flight = baseline_by_fid[f.flight_id]
            else:
                flight = planned_by_fid[f.flight_id]

            y = tail_ids.index(flight.tail_id)
            rect = ax.barh(
                y,
                flight.sta - flight.std,
                left=flight.std,
                color=COLORS[status]["c"],
                edgecolor=COLORS[status].get("edgecolor", None),
                hatch=COLORS[status].get("hatch", None),
            )

            ax.bar_label(rect, [flight.flight_id], label_type="center")

        if aog and aog.tail_id == tid:
            ax.barh(
                tail_ids.index(tid),
                aog.return_time - aog.start,
                left=aog.start,
                color=AOG_SHADE["c"],
                alpha=AOG_SHADE["alpha"],
                zorder=0,
            )

    ax.set_yticks(range(len(tail_ids)), tail_ids)
    ax.xaxis.set_major_formatter(formatter)
    ax.set_title(title)
    ax.set_xlim((300, 1500))
    ax.xaxis.set_major_locator(MultipleLocator(120))
    ax.invert_yaxis()


def render(baseline: Schedule, aog: AOG, planned: PlannedDay, path: str):

    fig, (top, bottom) = plt.subplots(
        2, 1, sharex=True, figsize=(14, 10), layout="constrained"
    )
    draw_day(
        top,
        baseline,
        PlannedDay(schedule=baseline, cancelled=[]),
        aog=aog,
        title="Before",
    )
    draw_day(bottom, baseline, planned, aog=aog, title="After")
    handles = [
        mpatches.Patch(
            facecolor=val["c"],
            edgecolor=val.get("edgecolor", None),
            hatch=val.get("hatch", None),
            label=label,
        )
        for label, val in COLORS.items()
    ]
    fig.legend(handles=handles, loc="outside right upper")
    fig.savefig(path, dpi=100, metadata={"Software": None})
    plt.close(fig)
