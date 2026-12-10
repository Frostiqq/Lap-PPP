import asyncio
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, Mock

import pytest

from hotel_booking.analytics import analyze, filter_by, find_rooms, price_limit
from hotel_booking.domain import AsyncBookingGateway, BookingConflict, StandardRoom, Suite
from hotel_booking.main import sample_rooms
from hotel_booking.models import Booking, Guest, Room, Status
from hotel_booking.services import Hotel
from hotel_booking.streaming import Batches, InvalidRecord, first_available, parse_record, summarize


@pytest.mark.parametrize("number,price", [(0, "0"), (-1, "20"), (1, "-1"), (1, "NaN")])
def test_invalid_room(number, price):
    with pytest.raises(ValueError):
        Room(number, "standard", Decimal(price))


def test_room_accepts_zero_and_rejects_unknown_status():
    assert Room(1, "standard", Decimal(0)).price == 0
    with pytest.raises(ValueError, match="status"):
        Room(1, "standard", Decimal(0), "unknown")


def test_invalid_booking_period():
    start = date(2027, 1, 1)
    with pytest.raises(ValueError):
        Booking(1, 1, 1, start, start)


@pytest.mark.parametrize("kind,multiplier", [(StandardRoom, 1), (Suite, 1.2)])
def test_room_pricing(kind, multiplier):
    room = kind(1, "test", Decimal(100))
    assert float(room.nightly_rate()) == pytest.approx(100 * multiplier)


def test_analytics():
    summary = analyze(sample_rooms())
    assert summary.room_types == {"standard", "suite"}
    assert summary.bookings == 1
    assert summary.cheapest_room.number == 101
    assert summary.revenue == Decimal("3850")


def test_book_cancel_duplicate_and_revenue(hotel, period):
    service, guest, payment, notifier = hotel
    assert service.cheapest(*period).number == 101
    booking = service.reserve(101, guest, *period)
    assert service.available(*period) == []
    payment.charge.assert_called_once_with(guest, Decimal("2850"))
    notifier.send.assert_called_once()
    with pytest.raises(BookingConflict):
        service.reserve(101, guest, *period)
    service.cancel(booking.id)
    assert service.available(*period)[0].number == 101
    assert service.revenue(3) == 2850


def test_payment_error_leaves_room_available(hotel, period):
    service, guest, payment, notifier = hotel
    payment.charge.side_effect = OSError("Gateway down")
    with pytest.raises(OSError):
        service.reserve(101, guest, *period)
    assert service.available(*period)
    notifier.send.assert_not_called()


def test_repository_error_refunds_payment(hotel, period):
    service, guest, payment, notifier = hotel
    service.bookings = Mock(wraps=service.bookings)
    service.bookings.add.side_effect = OSError("Write failed")
    with pytest.raises(OSError):
        service.reserve(101, guest, *period)
    payment.refund.assert_called_once_with("payment-1")
    notifier.send.assert_not_called()
    assert service.available(*period)


def test_notification_error_preserves_booking(hotel, period, caplog):
    service, guest, _, notifier = hotel
    notifier.send.side_effect = OSError("Delivery failed")
    assert service.reserve(101, guest, *period).id == 1
    assert service.available(*period) == []
    assert "Confirmation delivery failed" in caplog.text


def test_async_booking_boundary(period):
    gateway = Mock(spec=AsyncBookingGateway)
    assert isinstance(gateway.available, AsyncMock)
    gateway.available.return_value = True
    assert asyncio.run(gateway.available(101, *period))
    gateway.available.assert_awaited_once_with(101, *period)


def test_analytics_filter_and_index():
    rooms = sample_rooms()
    assert [room.number for room in filter_by(rooms, price_limit(Decimal(1000)))] == [101]
    assert find_rooms(rooms, number=201, room_type="suite") == [rooms[2]]
    assert not find_rooms(rooms, number=201, room_type="standard")


def test_console_hotel_rejects_duplicate_booking():
    hotel = Hotel(sample_rooms())
    assert hotel.set_booking(101, Status.BOOKED).status is Status.BOOKED
    with pytest.raises(ValueError, match="already booked"):
        hotel.set_booking(101, Status.BOOKED)
    assert hotel.set_booking(101, Status.AVAILABLE).status is Status.AVAILABLE


def test_streaming_requires_client_for_booked_room():
    with pytest.raises(InvalidRecord, match="require a client"):
        parse_record({"room_number": "1", "type": "suite", "price": "20", "status": "booked"})


def test_batch_keeps_final_partial_batch():
    assert list(Batches(iter([1, 2, 3]), 2)) == [[1, 2], [3]]
    with pytest.raises(ValueError, match="positive"):
        Batches([], 0)


def test_empty_stream_has_zero_revenue():
    result = summarize(iter(()))
    assert (result.count, result.bookings, result.revenue, result.cheapest_free) == (0, 0, 0, None)


def test_console_menu_accepts_booking_and_cancellation(monkeypatch, capsys):
    from hotel_booking.main import main

    answers = iter(("2", "101", "2", "101", "3", "101", "5", "0"))
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    monkeypatch.setattr("sys.argv", ["hotel"])
    main()
    transcript = capsys.readouterr().out
    assert "already booked" in transcript
    assert "available" in transcript
    assert "3850.00 UAH/night" in transcript


def test_demo_workflow(monkeypatch, capsys):
    from hotel_booking.main import main

    monkeypatch.setattr("sys.argv", ["hotel", "--demo"])
    main()
    assert "Available after cancellation: [101, 201]" in capsys.readouterr().out


def test_guest_requires_a_name():
    with pytest.raises(ValueError, match="name"):
        Guest(1, " ")


def test_first_available_preserves_filter_and_limit(tmp_path):
    source = tmp_path / "rooms.csv"
    source.write_text(
        "room_number,type,price,status,client\n"
        "1,standard,10,available,\n"
        "2,suite,20,available,\n"
        "3,suite,30,available,\n",
        encoding="utf-8",
    )
    rooms = first_available(source, 1, room_type="suite", max_price=Decimal(25))
    assert [item.room.number for item in rooms] == [2]
