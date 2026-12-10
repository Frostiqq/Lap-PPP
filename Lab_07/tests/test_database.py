from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest

from hotel_booking.database import Database, GuestRepository, NotFound, ReservationRepository, RoomRepository
from hotel_booking.domain import BookingConflict
from hotel_booking.models import Room


def test_sqlite_crud_and_booking_rollback(tmp_path, period):
    db = Database(tmp_path / "test.db")
    db.initialize()
    rooms, guests, bookings = RoomRepository(db), GuestRepository(db), ReservationRepository(db)
    rooms.add(Room(101, "standard", Decimal("12.49")))
    rooms.add(Room(201, "suite", Decimal("20.51")))
    rooms.update(Room(201, "suite", Decimal("25.50")))
    guest = guests.add("Max")
    guests.update(guest, "Max", "example@example.com")
    assert guests.get(guest)["guest_contact"] == "example@example.com"
    assert rooms.get(201).price == Decimal("25.50")
    assert rooms.revenue() == Decimal("37.99")
    assert [room.number for room in rooms.available(*period, max_price=Decimal(15))] == [101]
    booking = bookings.add(101, guest, *period)
    with pytest.raises(BookingConflict):
        bookings.add(101, guest, *period)
    assert len(bookings.history()) == 1
    assert [room.number for room in rooms.available(*period)] == [201]
    assert bookings.add(101, guest, period[1], period[1] + timedelta(days=1))
    bookings.cancel(booking.id)
    with pytest.raises(NotFound):
        bookings.get(booking.id)
    assert len(rooms.available(*period)) == 2
    rooms.delete(201)
    unused = guests.add("Unused")
    guests.delete(unused)
    with pytest.raises(NotFound):
        guests.get(unused)


def test_concurrent_reservations_do_not_double_book(tmp_path, period):
    db = Database(tmp_path / "test.db")
    db.initialize()
    RoomRepository(db).add(Room(101, "standard", Decimal(100)))
    guest = GuestRepository(db).add("Max")
    repository = ReservationRepository(db)

    def reserve(_):
        try:
            repository.add(101, guest, *period)
        except BookingConflict:
            return False
        return True

    with ThreadPoolExecutor(2) as executor:
        assert sorted(executor.map(reserve, range(2))) == [False, True]
