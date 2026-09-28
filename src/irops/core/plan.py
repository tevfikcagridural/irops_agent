from pydantic import BaseModel
from irops.world.models import Schedule

class PlannedDay(BaseModel):
    schedule: Schedule
    cancelled: list[str] = []
