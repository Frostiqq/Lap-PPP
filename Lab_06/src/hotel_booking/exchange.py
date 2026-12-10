import argparse
import json
import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TextIO

import yaml

from .models import Status
from .streaming import InvalidRecord, csv_rows, parse_record

logger = logging.getLogger(__name__)


class ConfigurationError(ValueError):
    pass


@dataclass(frozen=True)
class Config:
    room_types: frozenset[str]
    statuses: frozenset[str]


def load_config(path: Path) -> Config:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected a YAML mapping")
        types, statuses = data["room_types"], data["statuses"]
        if not all(
            isinstance(values, list) and values
            and all(isinstance(value, str) and value.strip() for value in values)
            for values in (types, statuses)
        ):
            raise ValueError("Expected nonempty room_types and statuses lists")
        if set(statuses) - {status.value for status in Status}:
            raise ValueError("Unknown configured status")
        return Config(frozenset(types), frozenset(statuses))
    except (OSError, KeyError, ValueError, yaml.YAMLError) as exc:
        raise ConfigurationError(f"{path}: {exc}") from exc


@contextmanager
def atomic_output(path: Path) -> Iterator[TextIO]:
    temp_path: Path | None = None
    try:
        with NamedTemporaryFile(
            dir=path.parent, prefix=f".{path.name}.", suffix=".tmp",
            mode="w", encoding="utf-8", delete=False,
        ) as stream:
            temp_path = Path(stream.name)
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@dataclass(frozen=True)
class ImportStats:
    valid: int
    invalid: int


def export_rooms(source: Path, target: Path, config: Config, *, strict: bool) -> ImportStats:
    valid = invalid = 0
    with atomic_output(target) as stream:
        stream.write("[")
        for line, row in enumerate(csv_rows(source), 2):
            try:
                item = parse_record(row)
                room = item.room
                if room.room_type not in config.room_types or room.status not in config.statuses:
                    raise InvalidRecord("Room type or status disallowed by configuration")
            except InvalidRecord as exc:
                invalid += 1
                logger.warning("Record %d: %s", line, exc)
                if strict:
                    raise InvalidRecord(f"Record {line}: {exc}") from exc
                continue
            if valid:
                stream.write(",")
            stream.write("\n  ")
            json.dump({
                "room_number": room.number, "room_type": room.room_type,
                "price": str(room.price), "status": room.status, "client": item.client,
            }, stream, ensure_ascii=False)
            valid += 1
        stream.write("\n]\n")
    logger.info("Exported %d records, skipped %d", valid, invalid)
    return ImportStats(valid, invalid)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("config", type=Path)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--log", type=Path)
    args = parser.parse_args()
    logging.basicConfig(filename=args.log, level=logging.INFO, encoding="utf-8")
    try:
        config = load_config(Path(os.getenv("HOTEL_CONFIG", str(args.config))))
        print(export_rooms(args.source, args.target, config, strict=args.strict))
    except (OSError, ValueError) as exc:
        logger.error("%s", exc)
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
