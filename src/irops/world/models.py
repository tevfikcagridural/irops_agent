from pydantic import BaseModel, model_validator, ValidationError, NonNegativeInt, Field
from typing import Literal, Any


class Airport(BaseModel):
    code: str
    role: Literal["hub", "spoke"]
    block_time: int | None = None
    mtt: NonNegativeInt


class Tail(BaseModel):
    tail_id: str
    ac_type: Literal["A320"] = "A320"
    seats: NonNegativeInt = 180
    base: str = "SAW"


class Flight(BaseModel):
    flight_id: str
    pair_id: str
    tail_id: str
    origin: str
    dest: str
    std: int = Field(ge=0, multiple_of=5)
    sta: int = Field(ge=0, multiple_of=5)

    @model_validator(mode='after')
    def check_std_smaller_than_sta(self):
        if self.std >= self.sta:
            raise ValueError("'sta' must be after 'std'")
        return self


class Schedule(BaseModel):
    schedule_id: str
    seed: NonNegativeInt
    airports: list[Airport]
    tails: list[Tail]
    flights: list[Flight]

    @model_validator(mode='after')
    def check_flight_integrity(self):
        for flight in self.flights:
            flight_tail = flight.tail_id
            fleet = [tail.tail_id for tail in self.tails]
            if flight_tail not in fleet:
                raise ValueError(
                    f"tail with id {flight_tail} is not applicable")
            flight_origin = flight.origin
            flight_dest = flight.dest
            airports = [ad.code for ad in self.airports]
            if flight_origin not in airports:
                raise ValueError(
                    f"airport with code {flight_origin} is not applicable")
            if flight_dest not in airports:
                raise ValueError(
                    f"airport with code {flight_dest} is not applicable")
        return self


class AOG(BaseModel):
    tail_id: str
    airport: str
    start: int
    return_time: int

    @model_validator(mode='after')
    def check_return_time_smaller_start(self):
        if self.return_time <= self.start:
            raise ValueError(f"Return time must be after start")
        return self


class Scenario(BaseModel):
    scenario_id: str
    schedule_id: str
    aog: AOG
    stratum: Literal["hub-short", "hub-medium", "hub-long",
                     "spoke-short", "spoke-medium", "spoke-long"]
    split: Literal["dev", "test"]
