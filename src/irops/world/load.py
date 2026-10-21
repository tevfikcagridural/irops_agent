from irops.world.models import Schedule, Scenario
from pathlib import Path
import json

def load_scenario(scenario_id: str, root: Path = Path("data/scenarios")) -> tuple[Schedule, Scenario]:
    with open(root / f"{scenario_id}.json", "r") as file:
        scenario = Scenario.model_validate(json.loads(file.read()))

    with open(root / f"{scenario.schedule_id}.json", "r") as file:
        schedule = Schedule.model_validate(json.loads(file.read()))

    return (schedule, scenario)
