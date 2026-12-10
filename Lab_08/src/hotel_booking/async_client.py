import argparse
import asyncio
from datetime import date
from typing import Any

import httpx


class AvailabilityClient:
    def __init__(
        self, client: httpx.AsyncClient, *, parallel: int = 4,
        timeout: float = 3.0, retries: int = 2,
    ) -> None:
        if parallel < 1 or timeout <= 0 or retries < 0:
            raise ValueError("Invalid parallelism, timeout or retry count")
        self.client = client
        self.semaphore = asyncio.Semaphore(parallel)
        self.timeout = timeout
        self.retries = retries

    async def check(self, start: date, end: date) -> list[dict[str, Any]]:
        for attempt in range(self.retries + 1):
            try:
                async with self.semaphore:
                    response = await self.client.get(
                        "/rooms/available",
                        params={"check_in": start.isoformat(), "check_out": end.isoformat()},
                        timeout=self.timeout,
                    )
                    response.raise_for_status()
                    result: list[dict[str, Any]] = response.json()
                    return result
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code not in {
                    429, 500, 502, 503, 504,
                }:
                    raise
                if attempt == self.retries:
                    raise
                await asyncio.sleep(0.1 * 2**attempt)
        raise RuntimeError("Retry loop unexpectedly exhausted")

    async def available(self, room: int, check_in: date, check_out: date) -> bool:
        return any(item["number"] == room for item in await self.check(check_in, check_out))

    async def check_periods(
        self, periods: list[tuple[date, date]],
    ) -> list[list[dict[str, Any]]]:
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(self.check(start, end)) for start, end in periods]
            return await asyncio.gather(*tasks)


async def run(base_url: str, periods: list[tuple[date, date]]) -> None:
    async with httpx.AsyncClient(base_url=base_url) as client:
        for period, results in zip(periods, await AvailabilityClient(client).check_periods(periods)):
            print(*period, [item["number"] for item in results])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--period", action="append", nargs=2, type=date.fromisoformat, required=True)
    args = parser.parse_args()
    asyncio.run(run(args.url, [tuple(period) for period in args.period]))


if __name__ == "__main__":
    main()
