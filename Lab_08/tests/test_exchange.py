import json
import sys

import pytest

from hotel_booking.exchange import export_rooms, load_config, main
from hotel_booking.streaming import InvalidRecord


@pytest.fixture
def exchange_files(tmp_path):
    source = tmp_path / "rooms.csv"
    source.write_text("room_number,type,price,status,client\n1,suite,20,booked,Max\n2,suite,-1,available,\n")
    config = tmp_path / "config.yaml"
    config.write_text("room_types: [suite]\nstatuses: [booked]\n")
    return source, config, tmp_path / "result.json"


def test_tolerant_import_and_strict_preserves_existing_output(exchange_files, caplog):
    source, config_path, target = exchange_files
    config = load_config(config_path)
    stats = export_rooms(source, target, config, strict=False)
    assert (stats.valid, stats.invalid) == (1, 1)
    original = target.read_bytes()
    assert json.loads(original)[0]["client"] == "Max"
    with pytest.raises(InvalidRecord) as failure:
        export_rooms(source, target, config, strict=True)
    assert failure.value.__cause__ is not None
    assert target.read_bytes() == original
    assert not list(target.parent.glob("*.tmp"))
    assert "Record 3" in caplog.text


def test_configuration_environment_override(exchange_files, monkeypatch):
    source, config, target = exchange_files
    monkeypatch.setenv("HOTEL_CONFIG", str(config))
    monkeypatch.setattr(sys, "argv", ["import", str(source), str(target), "missing.yaml"])
    main()
    assert json.loads(target.read_text())[0]["status"] == "booked"


def test_yaml_disallowed_status_is_excluded_from_json(exchange_files):
    source, config_path, target = exchange_files
    source.write_text(
        "room_number,type,price,status,client\n"
        "1,suite,20,booked,Max\n"
        "2,suite,25,available,\n",
        encoding="utf-8",
    )
    stats = export_rooms(source, target, load_config(config_path), strict=False)
    assert (stats.valid, stats.invalid) == (1, 1)
    assert [room["room_number"] for room in json.loads(target.read_text())] == [1]
