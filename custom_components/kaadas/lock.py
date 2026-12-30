# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""Read-only lock entity reflecting the interpreted Kaadas operation records."""
from __future__ import annotations

from typing import Any

from homeassistant.components.lock import LockEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .runtime import device_info


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]["lock_event"]
    async_add_entities([KaadasLockEntity(coordinator, entry)])


class KaadasLockEntity(CoordinatorEntity, LockEntity):
    """Lock state derived from operation records; remote lock/unlock is unsupported."""

    _attr_has_entity_name = True
    _attr_name = None

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_lock"

    @property
    def device_info(self) -> dict[str, Any]:
        return device_info(self.hass, self._entry)

    @property
    def is_locked(self) -> bool | None:
        unlocked = self.coordinator.state.engine.data.get("unlocked")
        if unlocked is None:
            return None
        return not bool(unlocked)

    async def async_lock(self, **kwargs: Any) -> None:
        raise HomeAssistantError("凯迪仕门锁暂不支持远程上锁")

    async def async_unlock(self, **kwargs: Any) -> None:
        raise HomeAssistantError("凯迪仕门锁暂不支持远程开锁")
