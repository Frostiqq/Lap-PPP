import os
import sqlite3
from pathlib import Path

from .database import Database, RoomRepository
from .main import sample_rooms
from .models import Status


def main() -> None:
    db = Database(Path(os.getenv("HOTEL_DB", "hotel.db")))
    db.initialize()
    rooms = RoomRepository(db)
    existing = {room.number for room in rooms.list()}
    for room in sample_rooms():
        if room.number not in existing:
            try:
                rooms.add(room.change_status(Status.AVAILABLE))
            except sqlite3.IntegrityError:
                if room.number not in {item.number for item in rooms.list()}:
                    raise
    print(f"{len(rooms.list())} rooms in {db.path}")


if __name__ == "__main__":
    main()
