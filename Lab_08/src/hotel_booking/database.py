from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
import sqlite3

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, create_engine, event
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from .domain import BookingConflict, validate_period
from .models import Booking, Room, Status


class Base(DeclarativeBase):
    pass


class RoomRow(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint("number > 0"),
        CheckConstraint("price >= 0"),
        CheckConstraint("status IN ('available', 'booked')"),
    )

    number: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    room_type: Mapped[str] = mapped_column(String(50))
    price: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    status: Mapped[str] = mapped_column(String(12), server_default="available")


class GuestRow(Base):
    __tablename__ = "guests"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    guest_contact: Mapped[str | None] = mapped_column(String(255))


class ReservationRow(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        CheckConstraint("check_out > check_in"),
        Index("ix_reservations_room_dates", "room_number", "check_in", "check_out"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    room_number: Mapped[int] = mapped_column(ForeignKey("rooms.number"))
    guest_id: Mapped[int] = mapped_column(ForeignKey("guests.id"))
    check_in: Mapped[date]
    check_out: Mapped[date]
    cancelled: Mapped[bool] = mapped_column(server_default="0")
    room: Mapped[RoomRow] = relationship()
    guest: Mapped[GuestRow] = relationship()


class NotFound(LookupError):
    pass


def make_engine(path: Path) -> Engine:
    engine = create_engine(URL.create("sqlite", database=str(path)))

    @event.listens_for(engine, "connect")
    def foreign_keys(connection: sqlite3.Connection, _: object) -> None:
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path

    def initialize(self) -> None:
        engine = make_engine(self.path)
        try:
            Base.metadata.create_all(engine)
        finally:
            engine.dispose()

    @contextmanager
    def connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys=ON")
            if write:
                connection.execute("BEGIN IMMEDIATE")
            with connection:
                yield connection
        finally:
            connection.close()


def _room(row: sqlite3.Row) -> Room:
    return Room(row["number"], row["room_type"], Decimal(str(row["price"])), Status(row["status"]))


def _last_id(cursor: sqlite3.Cursor) -> int:
    result = cursor.lastrowid
    if result is None:
        raise RuntimeError("SQLite did not return a row ID")
    return result


class RoomRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, room: Room) -> None:
        with self.db.connection(write=True) as db:
            db.execute("INSERT INTO rooms (number, room_type, price, status) VALUES (?, ?, ?, ?)",
                       (room.number, room.room_type, str(room.price), room.status))

    def get(self, number: int) -> Room:
        with self.db.connection() as db:
            row = db.execute("SELECT * FROM rooms WHERE number = ?", (number,)).fetchone()
            if row is None:
                raise NotFound("Room does not exist")
            return _room(row)

    def update(self, room: Room) -> None:
        with self.db.connection(write=True) as db:
            result = db.execute(
                "UPDATE rooms SET room_type = ?, price = ? WHERE number = ?",
                (room.room_type, str(room.price), room.number),
            )
            if not result.rowcount:
                raise NotFound("Room does not exist")

    def delete(self, number: int) -> None:
        with self.db.connection(write=True) as db:
            if not db.execute("DELETE FROM rooms WHERE number = ?", (number,)).rowcount:
                raise NotFound("Room does not exist")

    def list(self) -> list[Room]:
        with self.db.connection() as db:
            return [_room(row) for row in db.execute("SELECT * FROM rooms ORDER BY number")]

    def available(
        self, check_in: date, check_out: date,
        room_type: str | None = None, max_price: Decimal | None = None,
    ) -> list[Room]:
        validate_period(check_in, check_out)
        with self.db.connection() as db:
            rows = db.execute(
                """SELECT r.* FROM rooms AS r
                   WHERE (? IS NULL OR r.room_type = ?)
                     AND (? IS NULL OR r.price <= CAST(? AS NUMERIC))
                     AND NOT EXISTS (
                         SELECT 1 FROM reservations AS b
                         WHERE b.room_number = r.number AND b.cancelled = 0
                           AND b.check_in < ? AND b.check_out > ?
                     )
                   ORDER BY r.price, r.number""",
                (room_type, room_type, str(max_price) if max_price is not None else None,
                 str(max_price) if max_price is not None else None,
                 check_out.isoformat(), check_in.isoformat()),
            )
            return [_room(row).change_status(Status.AVAILABLE) for row in rows]

    def revenue(self) -> Decimal:
        with self.db.connection() as db:
            row = db.execute("SELECT COALESCE(SUM(ROUND(price * 100)), 0) FROM rooms").fetchone()
            return Decimal(int(row[0])) / 100


class GuestRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, name: str, contact: str | None = None) -> int:
        if not name.strip():
            raise ValueError("Guest name is required")
        with self.db.connection(write=True) as db:
            return _last_id(db.execute(
                "INSERT INTO guests (name, guest_contact) VALUES (?, ?)", (name.strip(), contact),
            ))

    def get(self, guest_id: int) -> dict[str, int | str | None]:
        with self.db.connection() as db:
            row = db.execute("SELECT * FROM guests WHERE id = ?", (guest_id,)).fetchone()
            if row is None:
                raise NotFound("Guest does not exist")
            return dict(row)

    def update(self, guest_id: int, name: str, contact: str | None = None) -> None:
        if not name.strip():
            raise ValueError("Guest name is required")
        with self.db.connection(write=True) as db:
            if not db.execute("UPDATE guests SET name = ?, guest_contact = ? WHERE id = ?",
                              (name.strip(), contact, guest_id)).rowcount:
                raise NotFound("Guest does not exist")

    def delete(self, guest_id: int) -> None:
        with self.db.connection(write=True) as db:
            if not db.execute("DELETE FROM guests WHERE id = ?", (guest_id,)).rowcount:
                raise NotFound("Guest does not exist")


def _booking(row: sqlite3.Row) -> Booking:
    return Booking(row["id"], row["room_number"], row["guest_id"],
                   date.fromisoformat(row["check_in"]), date.fromisoformat(row["check_out"]))


class ReservationRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def add(self, room: int, guest: int, check_in: date, check_out: date) -> Booking:
        validate_period(check_in, check_out)
        with self.db.connection(write=True) as db:
            if db.execute("SELECT 1 FROM rooms WHERE number = ?", (room,)).fetchone() is None:
                raise NotFound("Room does not exist")
            if db.execute("SELECT 1 FROM guests WHERE id = ?", (guest,)).fetchone() is None:
                raise NotFound("Guest does not exist")
            collision = db.execute(
                """SELECT 1 FROM reservations WHERE room_number = ? AND cancelled = 0
                   AND check_in < ? AND check_out > ? LIMIT 1""",
                (room, check_out.isoformat(), check_in.isoformat()),
            ).fetchone()
            if collision:
                raise BookingConflict("Room is already booked for this period")
            booking_id = _last_id(db.execute(
                """INSERT INTO reservations (room_number, guest_id, check_in, check_out)
                   VALUES (?, ?, ?, ?)""",
                (room, guest, check_in.isoformat(), check_out.isoformat()),
            ))
            db.execute("UPDATE rooms SET status = 'booked' WHERE number = ?", (room,))
            return Booking(booking_id, room, guest, check_in, check_out)

    def get(self, booking_id: int) -> Booking:
        with self.db.connection() as db:
            row = db.execute("SELECT * FROM reservations WHERE id = ? AND cancelled = 0",
                             (booking_id,)).fetchone()
            if row is None:
                raise NotFound("Active reservation does not exist")
            return _booking(row)

    def history(self) -> list[tuple[Booking, bool]]:
        with self.db.connection() as db:
            return [(_booking(row), bool(row["cancelled"]))
                    for row in db.execute("SELECT * FROM reservations ORDER BY id")]

    def cancel(self, booking_id: int) -> None:
        with self.db.connection(write=True) as db:
            row = db.execute("SELECT room_number FROM reservations WHERE id = ? AND cancelled = 0",
                             (booking_id,)).fetchone()
            if row is None:
                raise NotFound("Active reservation does not exist")
            db.execute("UPDATE reservations SET cancelled = 1 WHERE id = ?", (booking_id,))
            db.execute(
                """UPDATE rooms SET status = 'available' WHERE number = ?
                   AND NOT EXISTS (
                       SELECT 1 FROM reservations WHERE room_number = rooms.number AND cancelled = 0
                   )""",
                (row["room_number"],),
            )
