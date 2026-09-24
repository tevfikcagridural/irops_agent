import pytest
import json
from irops.world.models import Schedule

@ pytest.fixture
def mini_json():
    with open("data/fixtures/mini.json", "r") as file:
        return json.loads(file.read())

@pytest.fixture
def mini(mini_json):
    return Schedule.model_validate(mini_json)
