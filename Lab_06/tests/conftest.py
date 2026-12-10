from datetime import date
from decimal import Decimal
from unittest.mock import Mock

import pytest

from hotel_booking.domain import InMemoryRepository, Notifier, PaymentGateway, ReservationService
from hotel_booking.models import Guest, Room


@pytest.fixture
def period():
    return date(2027, 1, 10), date(2027, 1, 13)


@pytest.fixture
def hotel():
    payment, notifier = Mock(spec=PaymentGateway), Mock(spec=Notifier)
    payment.charge.return_value = "payment-1"
    room = Room(101, "standard", Decimal("950"))
    service = ReservationService([room], InMemoryRepository(), payment, notifier)
    return service, Guest(1, "Demo Guest"), payment, notifier
