from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Generic, Protocol, TypeVar

from .models import Booking, Guest, Room
from .services import cheapest, potential_revenue


@dataclass(frozen=True, slots=True)
class StandardRoom(Room):
    pass


@dataclass(frozen=True, slots=True)
class Suite(Room):
    def nightly_rate(self) -> Decimal:
        return (self.price * Decimal("1.20")).quantize(Decimal("0.01"))


T = TypeVar("T")


class Repository(Protocol[T]):
    def add(self, key: int, item: T) -> None: ...
    def get(self, key: int) -> T: ...
    def remove(self, key: int) -> None: ...
    def all(self) -> list[T]: ...


class InMemoryRepository(Generic[T]):
    def __init__(self) -> None:
        self._items: dict[int, T] = {}

    def add(self, key: int, item: T) -> None:
        if key in self._items:
            raise ValueError(f"Duplicate key {key}")
        self._items[key] = item

    def get(self, key: int) -> T:
        return self._items[key]

    def remove(self, key: int) -> None:
        del self._items[key]

    def all(self) -> list[T]:
        return list(self._items.values())

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, key: int) -> bool:
        return key in self._items


class PaymentGateway(ABC):
    @abstractmethod
    def charge(self, guest: Guest, amount: Decimal) -> str: ...

    @abstractmethod
    def refund(self, payment_id: str) -> None: ...


class Notifier(Protocol):
    def send(self, guest: Guest, message: str) -> None: ...


class AsyncBookingGateway(Protocol):
    async def available(self, room: int, check_in: date, check_out: date) -> bool: ...


class BookingConflict(ValueError):
    pass


def validate_period(check_in: date, check_out: date) -> None:
    if check_out <= check_in:
        raise ValueError("Check-out must be after check-in")


class ReservationService:
    def __init__(
        self, rooms: Iterable[Room], bookings: Repository[Booking],
        payment: PaymentGateway, notifier: Notifier,
    ) -> None:
        self.rooms = {room.number: room for room in rooms}
        self.bookings = bookings
        self.payment = payment
        self.notifier = notifier
        self._next_id = max((item.id for item in bookings.all()), default=0) + 1

    def available(self, check_in: date, check_out: date) -> list[Room]:
        validate_period(check_in, check_out)
        occupied = {
            item.room_number for item in self.bookings.all()
            if item.check_in < check_out and check_in < item.check_out
        }
        return [room for room in self.rooms.values() if room.number not in occupied]

    def cheapest(self, check_in: date, check_out: date) -> Room | None:
        return cheapest(self.available(check_in, check_out))

    def revenue(self, nights: int = 1) -> Decimal:
        if nights < 1:
            raise ValueError("Nights must be positive")
        return potential_revenue(self.rooms.values()) * nights

    def reserve(
        self, room_number: int, guest: Guest, check_in: date, check_out: date,
    ) -> Booking:
        room = self.rooms[room_number]
        if room not in self.available(check_in, check_out):
            raise BookingConflict("Room is already booked for this period")
        booking = Booking(self._next_id, room_number, guest.id, check_in, check_out)
        payment_id = self.payment.charge(guest, room.nightly_rate() * booking.nights)
        try:
            self.bookings.add(booking.id, booking)
        except Exception:
            self.payment.refund(payment_id)
            raise
        self._next_id += 1
        try:
            self.notifier.send(guest, f"Booking {booking.id} confirmed")
        except OSError:
            import logging
            logging.getLogger(__name__).exception("Confirmation delivery failed")
        return booking

    def cancel(self, booking_id: int) -> None:
        self.bookings.remove(booking_id)
