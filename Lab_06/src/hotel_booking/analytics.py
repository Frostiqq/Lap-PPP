from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal
from functools import wraps
from time import perf_counter
from timeit import timeit
from typing import ParamSpec, TypeVar

from .models import Room, Status
from .services import available, cheapest, potential_revenue

P = ParamSpec("P")
T = TypeVar("T")


def timed(function: Callable[P, T]) -> Callable[P, T]:
    @wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        start = perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            print(f"{function.__name__}: {perf_counter() - start:.6f} s")
    return wrapper


def price_limit(max_price: Decimal) -> Callable[[Room], bool]:
    return lambda room: room.price <= max_price


def filter_by(rooms: Iterable[Room], *predicates: Callable[[Room], bool]) -> list[Room]:
    return [room for room in rooms if all(predicate(room) for predicate in predicates)]


def find_rooms(rooms: Iterable[Room], **criteria: object) -> list[Room]:
    allowed = {"number", "room_type", "price", "status"}
    if criteria.keys() - allowed:
        raise ValueError(f"Unknown search fields: {criteria.keys() - allowed}")
    index = {room.number: room for room in rooms}
    number = criteria.pop("number", None)
    if number is not None and type(number) is not int:
        raise ValueError("Room number must be an integer")
    candidates = (index.get(number),) if isinstance(number, int) else tuple(index.values())
    return sorted(
        (room for room in candidates if room is not None
         and all(getattr(room, key) == value for key, value in criteria.items())),
        key=lambda room: (room.price, room.number),
    )


@dataclass
class Summary:
    room_types: set[str]
    free_rooms: list[Room]
    booked_rooms: list[Room]
    average_price: Decimal | None
    cheapest_room: Room | None
    by_type: dict[str, list[Room]]
    bookings: int
    revenue: Decimal


@timed
def analyze(rooms: Iterable[Room]) -> Summary:
    items = list(rooms)
    by_type: dict[str, list[Room]] = defaultdict(list)
    for room in items:
        by_type[room.room_type].append(room)
    statuses = Counter(room.status for room in items)
    return Summary(
        {room.room_type for room in items}, available(items),
        [room for room in items if room.status is Status.BOOKED],
        sum((room.price for room in items), Decimal(0)) / len(items) if items else None,
        cheapest(items), dict(by_type), statuses[Status.BOOKED], potential_revenue(items),
    )


def benchmark_lookup() -> None:
    """Compare repeated lookups after building an index once."""
    rooms = [Room(number, "standard", Decimal(950)) for number in range(1, 10001)]
    index = {room.number: room for room in rooms}
    target = rooms[-1].number
    repetitions = 1000
    linear = timeit(lambda: next(room for room in rooms if room.number == target), number=repetitions)
    indexed = timeit(lambda: index[target], number=repetitions)
    print(f"{repetitions} lookups: linear={linear:.6f} s, indexed={indexed:.6f} s")


if __name__ == "__main__":
    from .main import sample_rooms

    rooms = sample_rooms()
    print(analyze(rooms))
    print("Available below 1200 UAH:",
          [room.number for room in filter_by(available(rooms), price_limit(Decimal(1200)))])
    print("Standard rooms by price:", [room.number for room in find_rooms(rooms, room_type="standard")])
    print("Room 101:", find_rooms(rooms, number=101))
    benchmark_lookup()
