"""Export only operational values, without device or account identifiers."""

from datetime import UTC, datetime
from time import monotonic

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    """Summarise the in-memory coordinators without querying an appliance."""
    devices = []
    for device in entry.runtime_data or ():
        view = device.data
        interval = device.update_interval.total_seconds()
        devices.append(
            {
                "type": device.device_type,
                "last_success_utc": (
                    datetime.fromtimestamp(device.last_success, UTC).isoformat()
                    if device.last_success is not None
                    else None
                ),
                "consecutive_failures": device.retry.attempts,
                "state": view.state if view else None,
                "estimated": view.estimated if view else None,
                "stale": view.stale if view else None,
                "poll_interval_seconds": interval,
                "estimated_next_poll_in_seconds": (
                    max(0, round(device.last_poll + interval - monotonic()))
                    if device.last_poll is not None
                    else None
                ),
            }
        )
    return {"devices": devices}
