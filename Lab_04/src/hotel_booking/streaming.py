import csv
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from itertools import chain, islice
from pathlib import Path
from typing import Self, TypeVar

from .models import Room, Status

T = TypeVar("T")


class InvalidRecord(ValueError):
    pass


@dataclass(frozen=True)
class RoomRecord:
    room: Room
    client: str


def parse_record(record: dict[str, str]) -> RoomRecord:
    try:
        room = Room(
            int(record["room_number"]),
            (record.get("room_type") or record["type"]).strip(),
            Decimal(record["price"]),
            Status(record["status"].strip()),
        )
        client = (record.get("client") or "").strip()
        if room.status is Status.BOOKED and not client:
            raise ValueError("Booked rooms require a client")
    except (KeyError, ValueError, TypeError, AttributeError, InvalidOperation) as exc:
        raise InvalidRecord(f"Invalid room record: {exc}") from exc
    return RoomRecord(room, client)


def csv_rows(path: Path) -> Iterator[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = set(reader.fieldnames or ())
        if not {"room_number", "price", "status", "client"} <= fields or not (
            {"room_type", "type"} & fields
        ):
            raise InvalidRecord("Missing room CSV columns")
        yield from reader


def read_rooms(path: Path) -> Iterator[RoomRecord]:
    for row in clean_rows(csv_rows(path)):
        yield parse_record(row)


def clean_rows(rows: Iterable[dict[str, str]]) -> Iterator[dict[str, str]]:
    for row in rows:
        yield {key: value.strip() for key, value in row.items()
               if key is not None and value is not None}


def filter_rooms(
    records: Iterable[RoomRecord], *, status: Status | None = None,
    room_type: str | None = None, max_price: Decimal | None = None,
) -> Iterator[RoomRecord]:
    return (
        item for item in records
        if (status is None or item.room.status is status)
        and (room_type is None or item.room.room_type == room_type)
        and (max_price is None or item.room.price <= max_price)
    )


class Batches(Iterator[list[T]]):
    def __init__(self, records: Iterable[T], size: int) -> None:
        if size < 1:
            raise ValueError("Batch size must be positive")
        self.records = iter(records)
        self.size = size

    def __iter__(self) -> Self:
        return self

    def __next__(self) -> list[T]:
        batch = list(islice(self.records, self.size))
        if not batch:
            raise StopIteration
        return batch


@dataclass(frozen=True)
class StreamSummary:
    count: int
    bookings: int
    revenue: Decimal
    cheapest_free: Room | None


def summarize(records: Iterable[RoomRecord]) -> StreamSummary:
    count = bookings = 0
    revenue = Decimal(0)
    cheapest: Room | None = None
    for item in records:
        room = item.room
        count += 1
        revenue += room.price
        if room.status is Status.BOOKED:
            bookings += 1
        elif cheapest is None or (room.price, room.number) < (cheapest.price, cheapest.number):
            cheapest = room
    return StreamSummary(count, bookings, revenue, cheapest)


def first_available(
    path: Path, limit: int, *, room_type: str | None = None, max_price: Decimal | None = None,
) -> list[RoomRecord]:
    from contextlib import closing

    with closing(read_rooms(path)) as records:
        available = filter_rooms(
            records, status=Status.AVAILABLE, room_type=room_type, max_price=max_price,
        )
        return list(islice(available, limit))


def main() -> None:
    import argparse
    from contextlib import closing

    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("--first", type=int, default=3)
    parser.add_argument("--type", dest="room_type")
    parser.add_argument("--max-price", type=Decimal)
    args = parser.parse_args()
    if args.first < 0:
        parser.error("--first must be nonnegative")
    with closing(read_rooms(args.csv)) as records:
        filtered = filter_rooms(records, room_type=args.room_type, max_price=args.max_price)
        print(summarize(chain.from_iterable(Batches(filtered, 1000))))
    free = first_available(args.csv, args.first, room_type=args.room_type, max_price=args.max_price)
    print("First available:", [item.room.number for item in free])


if __name__ == "__main__":
    main()
