import pytest
import json
from irops.world.models import Schedule
from irops.world.models import AOG

@ pytest.fixture
def mini_json():
    with open("data/fixtures/mini.json", "r") as file:
        return json.loads(file.read())

@pytest.fixture
def mini(mini_json):
    return Schedule.model_validate(mini_json)

@pytest.fixture
def aog():
    return AOG(tail_id="TC-SIM02", airport="ESB", start=610, return_time=720)
