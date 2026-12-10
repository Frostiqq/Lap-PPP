import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from starlette.concurrency import run_in_threadpool

from .database import Database, GuestRepository, NotFound, ReservationRepository, RoomRepository
from .domain import BookingConflict, validate_period
from .models import Booking, Room


class Period(BaseModel):
    check_in: date
    check_out: date

    @model_validator(mode="after")
    def ordered_dates(self) -> "Period":
        validate_period(self.check_in, self.check_out)
        return self


class NewReservation(Period):
    room_number: int = Field(gt=0)
    guest_id: int = Field(gt=0)


class ReservationView(NewReservation):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ReservationHistoryView(BaseModel):
    booking: ReservationView
    cancelled: bool


class GuestInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    contact: str | None = Field(default=None, max_length=255)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class GuestView(GuestInput):
    id: int


class RoomView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: int
    room_type: str
    price: Decimal
    status: str


def create_app(database_path: Path) -> FastAPI:
    database = Database(database_path)
    rooms = RoomRepository(database)
    guests = GuestRepository(database)
    reservations = ReservationRepository(database)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await run_in_threadpool(database.initialize)
        yield

    app = FastAPI(title="Hotel Booking — Variant 8", version="0.8.0", lifespan=lifespan)

    @app.exception_handler(NotFound)
    async def missing(_: Request, exc: NotFound) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.exception_handler(BookingConflict)
    async def conflict(_: Request, exc: BookingConflict) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.get("/rooms", response_model=list[RoomView])
    def list_rooms() -> list[Room]:
        return rooms.list()

    @app.get("/rooms/available", response_model=list[RoomView])
    def available(
        check_in: date, check_out: date, room_type: str | None = None,
        max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    ) -> list[Room]:
        try:
            return rooms.available(check_in, check_out, room_type, max_price)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/rooms/cheapest", response_model=RoomView)
    def cheapest(
        check_in: date, check_out: date, room_type: str | None = None,
        max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    ) -> Room:
        available_rooms = available(check_in, check_out, room_type, max_price)
        if not available_rooms:
            raise NotFound("No available rooms")
        return available_rooms[0]

    @app.get("/rooms/revenue")
    def revenue(nights: Annotated[int, Query(ge=1)] = 1) -> dict[str, str | int]:
        return {"nights": nights, "revenue": f"{rooms.revenue() * nights:.2f}", "currency": "UAH"}

    @app.post("/guests", status_code=201)
    def register_guest(payload: GuestInput) -> GuestView:
        guest_id = guests.add(payload.name, payload.contact)
        return GuestView(id=guest_id, **payload.model_dump())

    @app.put("/guests/{guest_id}")
    def update_guest(guest_id: int, payload: GuestInput) -> GuestView:
        guests.update(guest_id, payload.name, payload.contact)
        return GuestView(id=guest_id, **payload.model_dump())

    @app.post("/reservations", status_code=201, response_model=ReservationView)
    def reserve(payload: NewReservation) -> Booking:
        return reservations.add(payload.room_number, payload.guest_id, payload.check_in, payload.check_out)

    @app.get("/reservations")
    def history() -> list[ReservationHistoryView]:
        return [
            ReservationHistoryView(booking=ReservationView.model_validate(item), cancelled=cancelled)
            for item, cancelled in reservations.history()
        ]

    @app.get("/reservations/{booking_id}", response_model=ReservationView)
    def find_reservation(booking_id: int) -> Booking:
        return reservations.get(booking_id)

    @app.delete("/reservations/{booking_id}", status_code=204)
    def cancel(booking_id: int) -> Response:
        reservations.cancel(booking_id)
        return Response(status_code=204)

    return app


app = create_app(Path(os.getenv("HOTEL_DB", "hotel.db")))
