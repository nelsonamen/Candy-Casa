"""Candy Casa. One integration, isolated local and hOn connections."""

from functools import partial

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_CLOSE, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession

from .const import CLOUD, LOCAL
from .coordinator import CycleCoordinator, storage
from .session import claim_session
from .sources import Appliance, HonAccount, Washer, check_hon_status

PLATFORMS = (Platform.SENSOR,)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    data = entry.data
    devices: list[CycleCoordinator] = []
    if data["source"] == LOCAL:
        washer = Washer(async_get_clientsession(hass), data["ip_address"], data["password"])
        devices.append(
            CycleCoordinator(
                hass,
                entry,
                entry.entry_id,
                washer.read,
                cloud=False,
                label=data["name"],
                manufacturer="Candy",
                model="Simply-Fi",
                device_type="WM",
            )
        )
    elif data["source"] == CLOUD:
        if pending := claim_session(hass, data["mobile_id"]):
            account, session = pending

            @callback
            def detach_on_stop(_event) -> None:
                session.detach()

            entry.async_on_unload(
                hass.bus.async_listen_once(EVENT_HOMEASSISTANT_CLOSE, detach_on_stop)
            )
            entry.async_on_unload(session.detach)
        else:
            account = HonAccount(
                async_create_clientsession(hass, raise_for_status=check_hon_status),
                data["email"],
                data["password"],
                data["mobile_id"],
            )
        entry.async_on_unload(account.close)
        for record in data["units"]:
            unit = Appliance(**record)
            devices.append(
                CycleCoordinator(
                    hass,
                    entry,
                    unit.device_key,
                    partial(account.read, unit),
                    cloud=True,
                    label=unit.name,
                    manufacturer=unit.brand,
                    model=unit.model,
                    device_type=unit.kind,
                )
            )
    else:
        return False

    for device in devices:
        await device.async_config_entry_first_refresh()
    entry.runtime_data = devices
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    if entry.data["source"] == LOCAL:
        await storage(hass, entry.entry_id).async_remove()
    else:
        for record in entry.data["units"]:
            await storage(hass, Appliance(**record).device_key).async_remove()
