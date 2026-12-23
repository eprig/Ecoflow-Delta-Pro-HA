"""EcoFlow Delta Pro Home Assistant integration."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import (
    CONF_ALLOW_CONTROL,
    CONF_HOST,
    CONF_PORT,
    DEFAULT_ALLOW_CONTROL,
    DEFAULT_PORT,
    DOMAIN,
)
from .coordinator import EcoflowCoordinator
from .protocol import EcoflowClient

_LOGGER = logging.getLogger(__name__)

READ_PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
]

# Only loaded when the user has enabled device control in the options.
CONTROL_PLATFORMS: list[Platform] = [
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.SELECT,
]


def _platforms(allow_control: bool) -> list[Platform]:
    return READ_PLATFORMS + CONTROL_PLATFORMS if allow_control else READ_PLATFORMS


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    host = entry.data[CONF_HOST]
    port = entry.data.get(CONF_PORT, DEFAULT_PORT)

    allow_control = entry.options.get(CONF_ALLOW_CONTROL, DEFAULT_ALLOW_CONTROL)

    client = EcoflowClient(host, port)
    coordinator = EcoflowCoordinator(hass, client, allow_control)

    await coordinator.async_setup()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(
        entry, _platforms(allow_control)
    )
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload so control entities are added or removed."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator: EcoflowCoordinator = hass.data[DOMAIN][entry.entry_id]
    # Use the mode the entry was set up with: entry.options may already have changed.
    if unloaded := await hass.config_entries.async_unload_platforms(
        entry, _platforms(coordinator.allow_control)
    ):
        hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_shutdown()
    return unloaded
