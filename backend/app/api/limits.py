import ipaddress
import math
import os
import time
from collections import deque
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request

TEN_MINUTES = 600
DAY = 86_400
PLANS_PER_DAY = 120


class Limiter:
    """Counts in memory, so it only holds while one instance serves everyone."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._calls: dict[str, deque[float]] = {}
        self._cleaned = clock()

    def __len__(self) -> int:
        return len(self._calls)

    def clear(self) -> None:
        self._calls.clear()

    def wait(self, key: str, limit: int, window: int) -> int:
        """Records the call and returns 0, or returns the seconds left without recording it."""
        now = self._clock()
        self._forget_old(now)
        calls = self._calls.setdefault(key, deque())
        while calls and calls[0] <= now - window:
            calls.popleft()
        if len(calls) >= limit:
            return math.ceil(calls[0] + window - now)
        calls.append(now)
        return 0

    def _forget_old(self, now: float) -> None:
        if now - self._cleaned < TEN_MINUTES:
            return
        self._cleaned = now
        self._calls = {
            key: calls for key, calls in self._calls.items() if calls and calls[-1] > now - DAY
        }


limiter = Limiter()


def caller(forwarded: str | None, direct: str, *, on_cloud_run: bool) -> str:
    """Google adds the real address last. Anything before it can be made up by the caller."""
    address = forwarded.split(",")[-1].strip() if forwarded and on_cloud_run else direct
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return address
    if parsed.version == 4:
        return address
    return str(ipaddress.ip_network(f"{address}/64", strict=False).network_address)


def caller_of(request: Request) -> str:
    return caller(
        request.headers.get("x-forwarded-for"),
        request.client.host if request.client else "unknown",
        on_cloud_run="K_SERVICE" in os.environ,
    )


def refuse(seconds: int, message: str) -> None:
    raise HTTPException(429, detail=message, headers={"Retry-After": str(seconds)})


def per_caller(name: str, limit: int) -> Callable[[str], Awaitable[None]]:
    async def check(who: Annotated[str, Depends(caller_of)]) -> None:
        if seconds := limiter.wait(f"{name}:{who}", limit, TEN_MINUTES):
            minutes = math.ceil(seconds / 60)
            plural = "" if minutes == 1 else "s"
            refuse(seconds, f"That's a lot at once. Try again in {minutes} minute{plural}.")

    return check


async def daily_plans() -> None:
    if seconds := limiter.wait("all-plans", PLANS_PER_DAY, DAY):
        refuse(seconds, "Chop has made all the plans it can today. Try again tomorrow.")
