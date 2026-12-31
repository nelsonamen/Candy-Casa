"""Two read-only entities share the same device, coordinator and update."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, STATE_OPTIONS
from .coordinator import CycleCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(
        sensor(device) for device in entry.runtime_data for sensor in (State, Progress)
    )


class CycleSensor(CoordinatorEntity[CycleCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, device: CycleCoordinator) -> None:
        super().__init__(device)
        self._attr_unique_id = f"{device.key}_{self._attr_translation_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device.key)},
            name=device.label,
            manufacturer=device.manufacturer,
            model=device.model,
        )

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data.state is not None


class State(CycleSensor):
    _attr_translation_key = "cycle_state"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATE_OPTIONS

    @property
    def icon(self) -> str:
        return {"TD": "mdi:tumble-dryer", "DW": "mdi:dishwasher", "WM": "mdi:washing-machine"}[
            self.coordinator.device_type
        ]

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.state

    @property
    def extra_state_attributes(self) -> dict:
        view = self.coordinator.data
        return {"stale": view.stale, "estimated": view.estimated}


class Progress(CycleSensor):
    _attr_translation_key = "progress"
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:progress-clock"

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.percent

    @property
    def extra_state_attributes(self) -> dict:
        view = self.coordinator.data
        return {
            "remaining_minutes": view.remaining,
            "estimated_end": view.finish,
            "stale": view.stale,
        }
