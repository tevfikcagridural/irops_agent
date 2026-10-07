from irops.viz.gantt import classify, render
from irops.core.plan import PlannedDay

def test_classify_unchanged(mini):

    classified = classify(mini, planned=PlannedDay(schedule=mini.model_copy(deep=True)))

    for flight in mini.flights:
        assert classified[flight.flight_id] == "unchanged"

def test_classify_delayed(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC103":
            flight.std, flight.sta = 730, 800

    classified = classify(mini, PlannedDay(schedule=schedule))
    for flight_id, status in classified.items():
        if flight_id == "OC103":
            assert status == "delayed"
        else:
            assert status == "unchanged"

def test_classify_reassigned(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC105":
            flight.tail_id = "TC-SIM01"

    classified = classify(mini, PlannedDay(schedule=schedule))
    for flight_id, status in classified.items():
        if flight_id == "OC105":
            assert status == "reassigned"
        else:
            assert status == "unchanged"

def test_classify_cancelled(mini):
    schedule = mini.model_copy(deep=True)
    schedule.flights = [f for f in schedule.flights if f.flight_id not in ["OC103", "OC104"]]
    classified = classify(mini, PlannedDay(schedule=schedule, cancelled=["OC103", "OC104"]))
    for flight_id, status in classified.items():
        if flight_id in ["OC103", "OC104"]:
            assert status == "cancelled"
        else:
            assert status == "unchanged"

def test_classify_reassigned_beats_delayed(mini):
    schedule = mini.model_copy(deep=True)
    for flight in schedule.flights:
        if flight.flight_id == "OC105":
            flight.tail_id = "TC-SIM01"
            flight.std = 600
    classified = classify(mini, PlannedDay(schedule=schedule))
    for flight_id, status in classified.items():
        if flight_id == "OC105":
            assert status == "reassigned"
        else:
            assert status == "unchanged"

def test_render_writes_png(mini, tmp_path):
    render(baseline=mini, aog=None, planned=PlannedDay(schedule=mini), path=tmp_path)
    with open(tmp_path / "scenario.png", "rb") as file:
        assert file.read(8) == b"\x89PNG\r\n\x1a\n"

def test_render_is_deterministic(mini, tmp_path):
    tmp_path1 = tmp_path / "first"
    tmp_path2 = tmp_path / "second"
    tmp_path1.mkdir(parents=True, exist_ok=True)
    tmp_path2.mkdir(parents=True, exist_ok=True)

    render(baseline=mini, aog=None, planned=PlannedDay(schedule=mini),path=tmp_path1)
    render(baseline=mini, aog=None, planned=PlannedDay(schedule=mini),path=tmp_path2)

    assert (tmp_path1 / "scenario.png").read_bytes() == (tmp_path2 / "scenario.png").read_bytes()
