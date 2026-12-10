from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal
from functools import wraps
from time import perf_counter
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
        set(by_type), available(items),
        [room for room in items if room.status is Status.BOOKED],
        sum((room.price for room in items), Decimal(0)) / len(items) if items else None,
        cheapest(items), dict(by_type), statuses[Status.BOOKED], potential_revenue(items),
    )


if __name__ == "__main__":
    from .main import sample_rooms

    print(analyze(sample_rooms()))
