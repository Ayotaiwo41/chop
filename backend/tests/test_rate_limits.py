import pytest
from fastapi.testclient import TestClient

from app.api import limits
from app.api.limits import Limiter, caller
from app.main import app


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_calls_over_the_limit_wait_for_the_window() -> None:
    clock = Clock()
    limiter = Limiter(clock)

    assert [limiter.wait("a", 2, 60) for _ in range(3)] == [0, 0, 60]
    clock.now += 45
    assert limiter.wait("a", 2, 60) == 15
    clock.now += 15
    assert limiter.wait("a", 2, 60) == 0


def test_callers_are_counted_apart() -> None:
    limiter = Limiter(Clock())

    assert limiter.wait("a", 1, 60) == 0
    assert limiter.wait("b", 1, 60) == 0


def test_old_callers_are_forgotten() -> None:
    clock = Clock()
    limiter = Limiter(clock)
    for number in range(50):
        limiter.wait(str(number), 1, 60)
    clock.now += limits.DAY + 1
    limiter.wait("new", 1, 60)

    assert len(limiter) == 1


@pytest.mark.parametrize(
    ("forwarded", "on_cloud_run", "expected"),
    [
        ("6.6.6.6, 203.0.113.9", True, "203.0.113.9"),
        ("6.6.6.6, 203.0.113.9", False, "10.0.0.1"),
        ("2001:db8:1:2:3:4:5:6", True, "2001:db8:1:2::"),
        ("nonsense", True, "nonsense"),
        (None, True, "10.0.0.1"),
    ],
)
def test_caller_cannot_be_faked(forwarded: str | None, on_cloud_run: bool, expected: str) -> None:
    assert caller(forwarded, "10.0.0.1", on_cloud_run=on_cloud_run) == expected


def test_too_many_requests_get_a_plain_message() -> None:
    client = TestClient(app)
    replies = [client.post("/preferences/parse", json={"text": "no eggs"}) for _ in range(11)]

    assert {reply.status_code for reply in replies[:10]} == {200}
    assert replies[10].status_code == 429
    assert replies[10].json()["detail"] == "That's a lot at once. Try again in 10 minutes."
    assert int(replies[10].headers["retry-after"]) > 0


def test_everyone_together_has_a_daily_plan_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(limits, "PLANS_PER_DAY", 1)
    client = TestClient(app)
    link = "/plans/not-a-real-id"

    assert client.get(link).status_code == 422
    reply = client.get(link)
    assert reply.status_code == 429
    assert "today" in reply.json()["detail"]
