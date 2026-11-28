"""Sensor platform for APSystems ECU-3."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    DOMAIN as SENSOR_DOMAIN,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    UnitOfElectricPotential,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfTemperature,
)

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
)

from .const import (
    CONF_CUSTOM_MODEL,
    CONF_INVERTER_MODEL,
    DATA_HOME,
    DATA_INVERTERS,
    DEFAULT_INVERTER_MODEL,
    DOMAIN,
    MANUFACTURER,
    MODEL,
)

from .coordinator import APSystemsECU3Coordinator


def _async_force_object_id(
    entity: Entity,
    object_id: str,
) -> None:
    """Force this entity's entity_id via the entity registry.

    Home Assistant does not always honour a translation-derived or
    manually assigned entity_id for entities using has_entity_name.
    This explicitly renames the entity through the registry, the
    same mechanism used by the "reset to default ID" button in the UI.
    """

    platform_domain = entity.entity_id.split(".", 1)[0]
    desired_entity_id = f"{platform_domain}.{object_id}"

    if entity.entity_id == desired_entity_id:
        return

    registry = er.async_get(
        entity.hass,
    )

    if registry.async_get(
        desired_entity_id,
    ) is not None:
        # Target ID already taken by another entity, don't clash.
        return

    registry.async_update_entity(
        entity.entity_id,
        new_entity_id=desired_entity_id,
    )


@dataclass(frozen=True, kw_only=True)
class ECU3SensorDescription(
    SensorEntityDescription,
):
    """ECU sensor description."""

    value_key: str


ECU_SENSORS = (
    ECU3SensorDescription(
        key="lifetime_generation",
        translation_key="lifetime_generation",
        value_key="lifetime_generation",
        native_unit_of_measurement="kWh",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    ECU3SensorDescription(
        key="today_generation",
        translation_key="today_generation",
        value_key="today_generation",
        native_unit_of_measurement="kWh",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL,
    ),
    ECU3SensorDescription(
        key="system_power",
        translation_key="system_power",
        value_key="system_power",
        native_unit_of_measurement=UnitOfPower.WATT,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    ECU3SensorDescription(
        key="inverters_online",
        translation_key="inverters_online",
        value_key="inverters_online",
        icon="mdi:access-point-check",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensors."""

    coordinator: APSystemsECU3Coordinator = (
        entry.runtime_data
    )

    entities: list[SensorEntity] = []

    home = coordinator.data.get(
        DATA_HOME,
        {},
    )

    ecu_id = home.get(
        "ecu_id",
        "unknown",
    )

    for description in ECU_SENSORS:
        entities.append(
            ECU3HomeSensor(
                coordinator,
                description,
                ecu_id,
            )
        )

    entities.append(
        ECU3IPAddressSensor(
            coordinator,
            ecu_id,
        )
    )

    inverter_model = (
        entry.options.get(
            CONF_INVERTER_MODEL,
            entry.data.get(
                CONF_INVERTER_MODEL,
                DEFAULT_INVERTER_MODEL,
            ),
        )
    )

    if inverter_model == "Custom":
        inverter_model = (
            entry.options.get(
                CONF_CUSTOM_MODEL,
                entry.data.get(
                    CONF_CUSTOM_MODEL,
                    "Custom",
                ),
            )
        )

    for inverter_serial, channels in (
        coordinator.data.get(
            DATA_INVERTERS,
            {},
        ).items()
    ):

        for channel in channels:

            entities.extend(
                [
                    InverterChannelSensor(
                        coordinator,
                        ecu_id,
                        inverter_serial,
                        inverter_model,
                        channel,
                        "power",
                    ),
                    InverterChannelSensor(
                        coordinator,
                        ecu_id,
                        inverter_serial,
                        inverter_model,
                        channel,
                        "voltage",
                    ),
                    InverterChannelSensor(
                        coordinator,
                        ecu_id,
                        inverter_serial,
                        inverter_model,
                        channel,
                        "frequency",
                    ),
                    InverterChannelSensor(
                        coordinator,
                        ecu_id,
                        inverter_serial,
                        inverter_model,
                        channel,
                        "temperature",
                    ),
                ]
            )

    async_add_entities(
        entities,
    )


class ECU3HomeSensor(
    CoordinatorEntity,
    SensorEntity,
):
    """ECU-level sensor."""

    entity_description: ECU3SensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator,
        description,
        ecu_id,
    ) -> None:

        super().__init__(
            coordinator,
        )

        self.entity_description = (
            description
        )

        self._attr_unique_id = (
            f"{ecu_id}_{description.key}"
        )

        self._object_id = (
            f"{DOMAIN}_{ecu_id}_{description.key}"
        )

        self._attr_device_info = DeviceInfo(
            identifiers={
                (
                    DOMAIN,
                    ecu_id,
                )
            },
            manufacturer=MANUFACTURER,
            model=MODEL,
            serial_number=ecu_id,
            sw_version=coordinator.data[
                DATA_HOME
            ].get(
                "software_version",
            ),
            name=f"APSystems ECU-3 {ecu_id}",
            configuration_url=f"http://{coordinator.host}",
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

    @property
    def native_value(
        self,
    ):
        """Return state."""

        return self.coordinator.data[
            DATA_HOME
        ].get(
            self.entity_description.value_key,
        )


class ECU3IPAddressSensor(
    CoordinatorEntity,
    SensorEntity,
):
    """IP address of the ECU-3 gateway (diagnostic)."""

    _attr_has_entity_name = True
    _attr_translation_key = "ip_address"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:ip-network"

    def __init__(
        self,
        coordinator,
        ecu_id,
    ) -> None:

        super().__init__(
            coordinator,
        )

        self._attr_unique_id = f"{ecu_id}_ip_address"

        self._object_id = f"{DOMAIN}_{ecu_id}_ip_address"

        self._attr_device_info = DeviceInfo(
            identifiers={
                (
                    DOMAIN,
                    ecu_id,
                )
            },
        )

    @property
    def available(
        self,
    ) -> bool:
        """The configured IP is known even if the ECU is unreachable."""

        return True

    @property
    def native_value(
        self,
    ):
        """Return the configured ECU-3 IP address."""

        return self.coordinator.host

    async def async_added_to_hass(
        self,
    ) -> None:
        """Run when entity about to be added to hass."""

        await super().async_added_to_hass()

        _async_force_object_id(
            self,
            self._object_id,
        )


class InverterChannelSensor(
    CoordinatorEntity,
    SensorEntity,
):
    """Micro-inverter channel sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator,
        ecu_id,
        inverter_serial,
        inverter_model,
        channel,
        metric,
    ) -> None:

        super().__init__(
            coordinator,
        )

        self._ecu_id = ecu_id
        self._serial = inverter_serial
        self._channel = channel
        self._metric = metric

        self._attr_unique_id = (
            f"{inverter_serial}_{channel}_{metric}"
        )

        self._object_id = (
            f"{inverter_serial}_{metric}_{channel.lower()}"
        )

        self._attr_translation_key = metric

        self._attr_translation_placeholders = {
            "channel": channel,
        }

        self._attr_device_info = DeviceInfo(
            identifiers={
                (
                    DOMAIN,
                    inverter_serial,
                )
            },
            manufacturer=MANUFACTURER,
            model=inverter_model,
            serial_number=inverter_serial,
            via_device=(
                DOMAIN,
                ecu_id,
            ),
            name=(
                f"{inverter_model} "
                f"{inverter_serial}"
            ),
        )

        if metric == "power":
            self._attr_native_unit_of_measurement = (
                UnitOfPower.WATT
            )
            self._attr_device_class = (
                SensorDeviceClass.POWER
            )
            self._attr_state_class = (
                SensorStateClass.MEASUREMENT
            )

        elif metric == "voltage":
            self._attr_native_unit_of_measurement = (
                UnitOfElectricPotential.VOLT
            )
            self._attr_device_class = (
                SensorDeviceClass.VOLTAGE
            )
            self._attr_state_class = (
                SensorStateClass.MEASUREMENT
            )

        elif metric == "frequency":
            self._attr_native_unit_of_measurement = (
                UnitOfFrequency.HERTZ
            )
            self._attr_state_class = (
                SensorStateClass.MEASUREMENT
            )

        elif metric == "temperature":
            self._attr_native_unit_of_measurement = (
                UnitOfTemperature.CELSIUS
            )
            self._attr_device_class = (
                SensorDeviceClass.TEMPERATURE
            )
            self._attr_state_class = (
                SensorStateClass.MEASUREMENT
            )

    @property
    def native_value(
        self,
    ):
        """Return sensor state."""

        return (
            self.coordinator.data[
                DATA_INVERTERS
            ]
            .get(
                self._serial,
                {},
            )
            .get(
                self._channel,
                {},
            )
            .get(
                self._metric,
            )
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