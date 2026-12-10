from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Self


class Status(StrEnum):
    AVAILABLE = "available"
    BOOKED = "booked"


@dataclass(frozen=True, slots=True)
class Room:
    number: int
    room_type: str
    price: Decimal
    status: Status = Status.AVAILABLE

    def __post_init__(self) -> None:
        if type(self.number) is not int or self.number < 1:
            raise ValueError("Room number must be a positive integer")
        if not self.room_type.strip():
            raise ValueError("Room type is required")
        if not self.price.is_finite() or self.price < 0:
            raise ValueError("Price must be finite and nonnegative")
        if not isinstance(self.status, Status):
            raise ValueError("Unknown room status")

    def change_status(self, status: Status) -> Self:
        return replace(self, status=status)

    def nightly_rate(self) -> Decimal:
        return self.price


@dataclass(frozen=True, slots=True)
class Guest:
    id: int
    name: str

    def __post_init__(self) -> None:
        if self.id < 1 or not self.name.strip():
            raise ValueError("Guest must have a positive ID and a name")


@dataclass(frozen=True, slots=True)
class Booking:
    id: int
    room_number: int
    guest_id: int
    check_in: date
    check_out: date

    def __post_init__(self) -> None:
        if min(self.id, self.room_number, self.guest_id) < 1:
            raise ValueError("Booking, room and guest IDs must be positive")
        if self.check_in >= self.check_out:
            raise ValueError("Check-out must be after check-in")

    @property
    def nights(self) -> int:
        return (self.check_out - self.check_in).days
