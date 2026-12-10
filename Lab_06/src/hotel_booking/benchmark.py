import csv
import tracemalloc
from contextlib import closing
from itertools import chain, count, islice
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from .streaming import first_available, read_rooms, summarize


def generate(path: Path, size: int) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("room_number", "type", "price", "status", "client"))
        for index in islice(count(1), size):
            booked = index % 5 == 0
            writer.writerow((
                index, "suite" if index % 3 == 0 else "standard",
                500 + index % 2000, "booked" if booked else "available",
                "Demo Guest" if booked else "",
            ))


def measure(path: Path, eager: bool) -> tuple[float, float, float, object]:
    tracemalloc.start()
    start = perf_counter()
    try:
        with closing(read_rooms(path)) as records:
            source = iter(list(records)) if eager else records
            first = next(source)
            first_time = perf_counter() - start
            result = summarize(chain((first,), source))
        return perf_counter() - start, tracemalloc.get_traced_memory()[1] / 2**20, first_time, result
    finally:
        tracemalloc.stop()


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("sizes", type=int, nargs="*", default=[10000, 100000, 500000])
    parser.add_argument("--early-rows", type=int, default=1_000_000)
    args = parser.parse_args()
    if args.early_rows < 1:
        parser.error("--early-rows must be positive")
    print("records,mode,seconds,peak_mib,first_seconds")
    with TemporaryDirectory() as directory:
        path = Path(directory) / "rooms.csv"
        for size in args.sizes:
            if size < 1:
                parser.error("sizes must be positive")
            generate(path, size)
            eager = measure(path, True)
            lazy = measure(path, False)
            assert eager[3] == lazy[3]
            for mode, row in (("eager", eager), ("lazy", lazy)):
                print(f"{size},{mode},{row[0]:.6f},{row[1]:.3f},{row[2]:.6f}", flush=True)
        generate(path, args.early_rows)
        start = perf_counter()
        first_available(path, 1)
        lazy_first = perf_counter() - start
        start = perf_counter()
        eager_first = list(islice([item for item in read_rooms(path)
                                  if item.room.status == "available"], 1))
        assert eager_first
        print(f"Early termination ({args.early_rows:,} rows): "
              f"lazy={lazy_first:.6f}s eager={perf_counter()-start:.6f}s")


if __name__ == "__main__":
    main()
