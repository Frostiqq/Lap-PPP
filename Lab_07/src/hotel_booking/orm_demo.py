import os
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from .database import ReservationRow, RoomRow, make_engine


def main() -> None:
    engine = make_engine(Path(os.getenv("HOTEL_DB", "hotel.db")))
    try:
        with Session(engine) as session:
            rooms = session.scalars(select(RoomRow).order_by(RoomRow.number))
            for room in rooms:
                print(room.number, room.room_type, f"{room.price:.2f} UAH")
            bookings = session.scalars(
                select(ReservationRow)
                .options(joinedload(ReservationRow.room), joinedload(ReservationRow.guest))
                .order_by(ReservationRow.id),
            )
            for booking in bookings:
                print(booking.id, booking.guest.name, booking.room.number,
                      booking.check_in, booking.check_out, "cancelled" if booking.cancelled else "active")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
