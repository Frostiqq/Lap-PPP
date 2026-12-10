from collections.abc import Iterable
from decimal import Decimal

from .models import Room, Status


def available(rooms: Iterable[Room]) -> list[Room]:
    return [room for room in rooms if room.status is Status.AVAILABLE]


def cheapest(rooms: Iterable[Room]) -> Room | None:
    return min(rooms, key=lambda room: (room.nightly_rate(), room.number), default=None)


def potential_revenue(rooms: Iterable[Room]) -> Decimal:
    """Return the revenue for one night if every supplied room is sold."""
    return sum((room.nightly_rate() for room in rooms), Decimal(0))


class Hotel:
    def __init__(self, rooms: Iterable[Room]) -> None:
        self.rooms = {room.number: room for room in rooms}

    def set_booking(self, number: int, status: Status) -> Room:
        if number not in self.rooms:
            raise ValueError("Room does not exist")
        room = self.rooms[number]
        if room.status is status:
            raise ValueError(f"Room {number} is already {status}")
        updated = room.change_status(status)
        self.rooms[number] = updated
        return updated
