from datetime import date
from decimal import Decimal
from typing import TypedDict

from .domain import InMemoryRepository, PaymentGateway, ReservationService, StandardRoom, Suite
from .models import Booking, Guest


class ConsolePayment(PaymentGateway):
    def charge(self, guest: Guest, amount: Decimal) -> str:
        print(f"Demo payment for {guest.name}: {amount:.2f} UAH")
        return f"demo-{guest.id}"

    def refund(self, payment_id: str) -> None:
        print(f"Demo refund: {payment_id}")


class ConsoleNotifier:
    def send(self, guest: Guest, message: str) -> None:
        print(f"{guest.name}: {message}")


class Receipt(TypedDict):
    booking_id: int
    room_number: int
    nights: int


def main() -> None:
    rooms = [StandardRoom(101, "standard", Decimal("950")),
             Suite(201, "suite", Decimal("1850"))]
    print("Nightly rates:", [(room.number, room.nightly_rate()) for room in rooms])
    bookings = InMemoryRepository[Booking]()
    service = ReservationService(rooms, bookings, ConsolePayment(), ConsoleNotifier())
    start, end = date(2027, 1, 10), date(2027, 1, 12)
    room = service.cheapest(start, end)
    if room is None:
        return
    booking = service.reserve(room.number, Guest(1, "Demo guest"), start, end)
    receipt: Receipt = {"booking_id": booking.id, "room_number": booking.room_number,
                        "nights": booking.nights}
    print(receipt, "active bookings:", len(bookings))
    print("Available:", [item.number for item in service.available(start, end)])
    if booking.id in bookings:
        service.cancel(booking.id)
    print("Available after cancellation:", [item.number for item in service.available(start, end)])
    print(f"Potential nightly revenue: {service.revenue():.2f} UAH")


if __name__ == "__main__":
    main()
