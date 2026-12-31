"""One read and one shared state machine per physical appliance."""

import logging
from collections.abc import Awaitable, Callable
from datetime import timedelta
from time import monotonic, time

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import CLOUD_INTERVAL, DOMAIN, GRACE_SECONDS, IDLE_GRACE_SECONDS
from .cycle import Cycle, Reading, Retry, View, local_interval
from .sources import CredentialsRejected, InvalidReading, Unreachable

_LOGGER = logging.getLogger(__name__)


def standby_interval(elapsed: float) -> int:
    """Keep short wake-up latency initially, then cap retries at one per minute."""
    if elapsed >= 600:
        return 60
    return 30 if elapsed >= 180 else 15


def storage(hass: HomeAssistant, key: str) -> Store:
    return Store(hass, 1, f"{DOMAIN}.cycle_{key}")


class CycleCoordinator(DataUpdateCoordinator[View]):
    """Convert network failures into a grace period before marking unavailable."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        key: str,
        read: Callable[[], Awaitable[Reading]],
        *,
        cloud: bool,
        label: str,
        manufacturer: str,
        model: str,
        device_type: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{key[:8]}",
            update_interval=timedelta(seconds=60),
            always_update=False,
        )
        self.key = key
        self.label = label
        self.model = model
        self.manufacturer = manufacturer
        self.device_type = device_type
        self.read = read
        self.cloud = cloud
        self.retry = Retry()
        self.cycle = Cycle()
        self.store = storage(hass, key)
        self.checkpoint = 0.0
        self.had_checkpoint = False
        self.last_poll: float | None = None
        self.last_success: float | None = None

    async def _async_setup(self) -> None:
        saved = await self.store.async_load()
        # Even an expired cycle snapshot makes a power-off estimate unsafe at startup.
        self.had_checkpoint = bool(saved)
        self.cycle = Cycle.restore(saved, time())

    async def _async_update_data(self) -> View:
        try:
            reading = await self.read()
        except CredentialsRejected:
            self.last_poll = None
            raise ConfigEntryAuthFailed("Check the hOn account") from None
        except Unreachable as err:
            # A powered-down local washer may disconnect its Wi-Fi entirely.
            idle = not self.cloud and not self.cycle.active and not isinstance(err, InvalidReading)
            minimum = CLOUD_INTERVAL if self.cloud else (60 if idle else 1)
            self.last_poll = monotonic()
            now = time()
            wait, expired, warn = self.retry.failure(now, minimum)
            state = self.cycle.last_state
            if idle and (
                state in ("ready", "off", "finished") or (state is None and not self.had_checkpoint)
            ):
                since = self.retry.since
                elapsed = now - since if since is not None else 0
                timed_out = elapsed >= IDLE_GRACE_SECONDS
                if state is None or (state in ("ready", "finished") and timed_out):
                    if state == "finished":
                        # Retire this completion so a retained end code cannot notify twice.
                        self.cycle = Cycle()
                        self.had_checkpoint = False
                    self.update_interval = timedelta(seconds=standby_interval(elapsed))
                    return View("off", 0, stale=True, estimated=True)
                delay = local_interval(state)
                if state == "off":
                    delay = standby_interval(elapsed)
                self.update_interval = timedelta(seconds=delay)
                return self.cycle.view(stale=True)
            self.update_interval = timedelta(seconds=wait)
            if warn and not idle:
                _LOGGER.warning("No valid status for %s for three minutes. Retrying", self.name)
            old_checkpoint = self.checkpoint == 0 and now - self.cycle.last_seen > GRACE_SECONDS
            if expired or self.cycle.last_state is None or (old_checkpoint and self.cycle.active):
                return View()
            return self.cycle.view(stale=True)

        if self.retry.warned:
            _LOGGER.info("Communication restored for %s", self.name)
        self.retry.clear()
        instant = time()
        self.last_poll = monotonic()
        self.last_success = instant
        previous = self.cycle.last_state
        result = self.cycle.advance(reading, instant)
        interval = CLOUD_INTERVAL if self.cloud else local_interval(result.state)
        self.update_interval = timedelta(seconds=interval)
        # One small record on transitions and, while active, every five minutes.
        if (
            previous != result.state and (self.cycle.active or previous in ("running", "paused"))
        ) or (self.cycle.active and instant - self.checkpoint >= 300):
            self.checkpoint = instant
            await self.store.async_save(self.cycle.snapshot())
        return result
