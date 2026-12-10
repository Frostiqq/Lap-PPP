"""Lab 4 experiment. Run mypy on this file to see three intentional errors."""

from hotel_booking.domain import InMemoryRepository
from hotel_booking.models import Guest, Room

room_number: int = "101"


def nights() -> int:
    return "three"


rooms: InMemoryRepository[Room] = InMemoryRepository()
rooms.add(1, Guest(1, "Demo Guest"))
