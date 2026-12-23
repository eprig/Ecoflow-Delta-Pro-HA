"""DataUpdateCoordinator for EcoFlow Delta Pro."""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, SCAN_INTERVAL
from .protocol import EcoflowClient

_LOGGER = logging.getLogger(__name__)


def flag(key: str, on_value: int = 1) -> Callable[[dict], bool | None]:
    """Return a reader that is None (unknown) until the device has reported key."""

    def _read(data: dict) -> bool | None:
        value = data.get(key)
        return None if value is None else value == on_value

    return _read


def positive(key: str) -> Callable[[dict], bool | None]:
    """Like flag(), but on for any value above zero."""

    def _read(data: dict) -> bool | None:
        value = data.get(key)
        return None if value is None else value > 0

    return _read


class EcoflowCoordinator(DataUpdateCoordinator[dict]):
    """Manages a single EcoFlow Delta Pro connection and distributes data to entities."""

    def __init__(
        self, hass: HomeAssistant, client: EcoflowClient, allow_control: bool = False
    ) -> None:
        self._client = client
        self.allow_control = allow_control
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL),
        )

    async def async_setup(self) -> None:
        """Start the client and register the push-data callback."""
        self._client.register_callback(self._on_device_data)
        await self._client.start()

    async def async_shutdown(self) -> None:
        """Stop polling and the client connection."""
        await super().async_shutdown()
        await self._client.stop()

    def _on_device_data(self, data: dict) -> None:
        """Called by the client whenever the device pushes a data update."""
        self.async_set_updated_data(data)

    async def _async_update_data(self) -> dict:
        """Periodic poll: request fresh data from the device."""
        if not self._client.connected:
            raise UpdateFailed("Not connected to EcoFlow device")
        try:
            await self._client.request_all()
        except ConnectionError as exc:
            raise UpdateFailed(str(exc)) from exc
        return self._client.data or self.data or {}

    async def async_send_command(self, *packets: bytes) -> None:
        """Send one or more control packets to the device."""
        if not self.allow_control:
            raise HomeAssistantError(
                "EcoFlow Delta Pro is in read-only mode; enable device control "
                "in the integration options to send commands"
            )
        try:
            for packet in packets:
                await self._client.send_command(packet)
        except ConnectionError as exc:
            raise HomeAssistantError(str(exc)) from exc
