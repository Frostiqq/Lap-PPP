import asyncio
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, Mock

import pytest

from hotel_booking.analytics import analyze
from hotel_booking.domain import AsyncBookingGateway, BookingConflict, StandardRoom, Suite
from hotel_booking.models import Booking, Room
from hotel_booking.main import sample_rooms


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
