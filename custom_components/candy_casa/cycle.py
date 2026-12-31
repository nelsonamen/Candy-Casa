"""Time-based progress, independent of Home Assistant and the transport."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from math import ceil, isfinite

from .const import GRACE_SECONDS


@dataclass(frozen=True)
class Reading:
    state: str
    seconds: int | None = None


@dataclass(frozen=True)
class View:
    state: str | None = None
    percent: int | None = None
    remaining: int | None = None
    finish: str | None = None
    stale: bool = False
    estimated: bool = False


@dataclass
class Cycle:
    """Track only confirmed activity. A selected duration does not start a cycle."""

    last_state: str | None = None
    last_seen: float = 0
    elapsed: float = 0
    percent: int | None = None
    seconds: int | None = None
    started: bool = False

    @property
    def active(self) -> bool:
        return self.started and self.last_state in ("running", "paused")

    def snapshot(self) -> dict:
        return asdict(self) if self.active else {}

    @classmethod
    def restore(cls, data: object, now: float) -> Cycle:
        if not isinstance(data, dict):
            return cls()
        try:
            previous = cls(**data)
            if (
                previous.active
                and 0 <= now - previous.last_seen <= 600
                and isfinite(previous.elapsed)
                and 0 <= previous.elapsed < 86400
                and (previous.percent is None or 0 <= previous.percent <= 99)
                and (previous.seconds is None or 0 <= previous.seconds < 86400)
            ):
                return previous
        except ValueError, TypeError, OverflowError:
            pass
        return cls()

    def advance(self, reading: Reading, now: float) -> View:
        state, seconds = reading.state, reading.seconds
        delta = max(0, now - self.last_seen)
        continuing = self.active and delta <= 600
        # A long outage and a new, much longer estimate may mean another load.
        if (
            delta > GRACE_SECONDS
            and seconds is not None
            and self.seconds is not None
            and seconds > self.seconds + 300
        ):
            continuing = False
        if state == "finished":
            # hOn can retain mode 7 for hours, even after a restart.
            if not continuing and self.last_state != "finished":
                state = "off"
            self.elapsed = 0
            self.percent = 100 if state == "finished" else 0
            seconds = None
        elif state in ("running", "paused"):
            if not continuing:
                self.elapsed, self.percent = 0, None
            elif self.last_state == "running":
                self.elapsed += delta
            if state == "running" and seconds is not None and seconds > 0:
                estimate = int(100 * self.elapsed / (self.elapsed + seconds))
                self.percent = min(99, max(self.percent or 0, estimate))
            elif state == "running" and seconds == 0 and self.percent is not None:
                self.percent = 99
            elif state == "paused" and seconds is None and continuing:
                seconds = self.seconds
        else:
            self.elapsed = 0
            self.percent = None if state == "error" else 0
            seconds = None
        self.started = state == "running" or (state == "paused" and continuing)
        self.last_state, self.last_seen, self.seconds = state, now, seconds
        return self.view()

    def view(self, *, stale: bool = False) -> View:
        finish = None
        if self.last_state == "running" and self.seconds and not stale:
            finish = (
                datetime.fromtimestamp(self.last_seen + self.seconds, UTC)
                .replace(second=0, microsecond=0)
                .isoformat()
            )
        return View(
            self.last_state,
            self.percent,
            ceil(self.seconds / 60) if self.seconds is not None else None,
            finish,
            stale,
        )


@dataclass
class Retry:
    """Count outages in wall time, not in number of failed requests."""

    since: float | None = None
    attempts: int = 0
    warned: bool = False

    def clear(self) -> None:
        self.since, self.attempts, self.warned = None, 0, False

    def failure(self, now: float, minimum: int) -> tuple[int, bool, bool]:
        if self.since is None:
            self.since = now
        self.attempts += 1
        left = GRACE_SECONDS - max(0, now - self.since)
        expired = left <= 0
        warn = expired and not self.warned
        self.warned |= expired
        interval = max(minimum, min(300, 15 * (2 ** min(5, self.attempts - 1))))
        if not expired:
            interval = max(minimum, min(interval, ceil(left)))
        return interval, expired, warn


def local_interval(state: str) -> int:
    if state == "ready":
        return 10
    if state in ("off", "running"):
        return 15
    if state == "paused":
        return 30
    return 60
