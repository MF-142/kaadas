# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""门铃访客抓拍图像实体。"""
from __future__ import annotations

import io
import logging
from datetime import datetime
from pathlib import Path

import aiohttp
from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .runtime import device_info

_LOGGER = logging.getLogger(__name__)


def _rotate_to_jpeg(image_bytes: bytes) -> bytes:
    """旋转 90 度并统一编码为 JPEG；在 executor 中执行避免阻塞事件循环。"""
    from PIL import Image

    with Image.open(io.BytesIO(image_bytes)) as image:
        rotated = image.rotate(90, expand=True)
        if rotated.mode not in ("RGB", "L"):
            rotated = rotated.convert("RGB")
        output = io.BytesIO()
        rotated.save(output, format="JPEG", quality=90)
        return output.getvalue()


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    data = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([KaadasDoorbellImage(hass, data["doorbell"], entry)])


class KaadasDoorbellImage(CoordinatorEntity, ImageEntity):
    """门铃抓拍图像实体。"""

    _attr_content_type = "image/jpeg"

    def __init__(self, hass: HomeAssistant, coordinator, entry: ConfigEntry) -> None:
        CoordinatorEntity.__init__(self, coordinator)
        ImageEntity.__init__(self, hass)
        self._entry = entry
        self._attr_name = "访客抓拍"
        self._attr_unique_id = f"{entry.entry_id}_doorbell_image"
        self._cached_image: bytes | None = None
        self._last_event_id: str | None = None
        self._image_last_updated: datetime | None = None

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def device_info(self):
        return device_info(self.hass, self._entry)

    @property
    def extra_state_attributes(self):
        """实体详情页显示的文字信息。"""
        data = self.coordinator.data
        return {
            "event_id": data.get("event_id"),
            "thumb_url": data.get("thumb_url"),
            "text_content": data.get("text_content"),
            "time": data.get("time"),
            "local_image": "/local/kaadas/doorbell_latest.jpg",
        }

    @property
    def image_last_updated(self) -> datetime | None:
        """HA 用此判断图片是否更新，前端会自动刷新。"""
        return self._image_last_updated

    async def async_image(self) -> bytes | None:
        """下载、旋转并缓存图片；失败时保留上一次抓拍。"""
        event_id = self.coordinator.data.get("event_id")
        thumb_url = self.coordinator.data.get("thumb_url")

        if not thumb_url:
            return self._cached_image

        if event_id and event_id == self._last_event_id and self._cached_image:
            return self._cached_image

        try:
            async with async_get_clientsession(self.hass).get(thumb_url, timeout=10) as response:
                if response.status != 200:
                    _LOGGER.debug("下载门铃图片失败，HTTP %s", response.status)
                    return self._cached_image
                image_bytes = await response.read()
            processed = await self.hass.async_add_executor_job(_rotate_to_jpeg, image_bytes)
        except (aiohttp.ClientError, TimeoutError, OSError, ValueError) as err:
            # 仅记录异常类型，避免把可能带签名的图片地址写入日志。
            _LOGGER.warning("下载或处理门铃图片失败：%s", type(err).__name__)
            return self._cached_image

        self._cached_image = processed
        self._last_event_id = event_id
        self._image_last_updated = dt_util.utcnow()

        local_path = Path(self.hass.config.path("www", "kaadas", "doorbell_latest.jpg"))

        def _write_local() -> None:
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_bytes(processed)

        try:
            await self.hass.async_add_executor_job(_write_local)
        except OSError as err:
            _LOGGER.debug("门铃图片写入本地失败：%s", type(err).__name__)

        return processed
