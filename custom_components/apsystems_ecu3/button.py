"""Button platform for APSystems ECU-3."""

from __future__ import annotations

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DATA_HOME, DOMAIN
from .sensor import _async_force_object_id


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up buttons."""

    ecu_id = entry.runtime_data.data.get(DATA_HOME, {}).get(
        "ecu_id",
        "unknown",
    )

    async_add_entities([ECU3ReloadButton(entry, ecu_id)])


class ECU3ReloadButton(ButtonEntity):
    """Soft-reload the integration without restarting Home Assistant."""

    _attr_has_entity_name = True
    _attr_translation_key = "reload"
    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        entry: ConfigEntry,
        ecu_id: str,
    ) -> None:

        self._entry = entry
        self._attr_unique_id = f"{ecu_id}_reload"
        self._object_id = f"{DOMAIN}_{ecu_id}_reload"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, ecu_id)},
        )

    async def async_added_to_hass(
        self,
    ) -> None:
        """Run when entity about to be added to hass."""

        await super().async_added_to_hass()

        _async_force_object_id(
            self,
            self._object_id,
        )

    async def async_press(
        self,
    ) -> None:
        """Reload the config entry (re-reads the ECU, rediscovers inverters)."""

        self.hass.async_create_task(
            self.hass.config_entries.async_reload(
                self._entry.entry_id,
            )
        )
