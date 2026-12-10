import asyncio
from decimal import Decimal

import httpx
from fastapi.testclient import TestClient

from hotel_booking.api import create_app
from hotel_booking.async_client import AvailabilityClient
from hotel_booking.database import Database, RoomRepository
from hotel_booking.models import Room


def test_api_reservation_flow(tmp_path, period):
    path = tmp_path / "api.db"
    with TestClient(create_app(path)) as client:
        RoomRepository(Database(path)).add(Room(101, "standard", Decimal("950")))
        dates = dict(zip(("check_in", "check_out"), (day.isoformat() for day in period)))
        assert client.get("/rooms").json()[0]["number"] == 101
        assert client.get("/rooms/cheapest", params=dates).json()["number"] == 101
        assert client.get("/rooms/revenue").json()["revenue"] == "950.00"
        guest = client.post("/guests", json={"name": "Max"})
        assert guest.status_code == 201
        guest_id = guest.json()["id"]
        updated = client.put(f"/guests/{guest_id}", json={"name": "Maksym", "contact": "demo@example.com"})
        assert updated.status_code == 200
        assert updated.json() == {"id": guest_id, "name": "Maksym", "contact": "demo@example.com"}
        assert client.put("/guests/999", json={"name": "Missing"}).status_code == 404
        assert client.put(f"/guests/{guest_id}", json={"name": "  "}).status_code == 422
        payload = dict(dates, guest_id=guest_id, room_number=101)
        booking = client.post("/reservations", json=payload)
        assert booking.status_code == 201
        url = f"/reservations/{booking.json()['id']}"
        assert client.get(url).status_code == 200
        assert client.post("/reservations", json=payload).status_code == 409
        assert client.get("/rooms/available", params=dates).json() == []
        assert client.delete(url).status_code == 204
        assert client.get(url).status_code == 404
        assert client.get("/reservations").json()[0]["cancelled"]
        assert len(client.get("/rooms/available", params=dates).json()) == 1


def test_async_availability_retries_transient_failure(period):
    async def scenario():
        requests = []

        def handler(request):
            requests.append(request)
            if len(requests) == 1:
                return httpx.Response(503)
            return httpx.Response(200, json=[{"number": 101}])

        async with httpx.AsyncClient(
            base_url="http://test", transport=httpx.MockTransport(handler),
        ) as client:
            gateway = AvailabilityClient(client, parallel=1, retries=1)
            assert await gateway.check_periods([period, period]) == [
                [{"number": 101}], [{"number": 101}],
            ]
        assert len(requests) == 3

    asyncio.run(scenario())
