# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""Optional real-time WebSocket accelerator for the Kaadas cloud.

Polling coordinators remain active, so a WebSocket outage or an unsupported
account token never breaks the integration: it simply falls back to polling.
"""
from __future__ import annotations

import asyncio
import logging

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    CONF_ENABLE_WS,
    CONF_TOKEN,
    CONF_WIFI_SN,
    WS_HEARTBEAT_INTERVAL,
    WS_HEARTBEAT_PAYLOAD,
    WS_RECONNECT_BASE,
    WS_RECONNECT_MAX,
    WS_URL,
)
from .ws_protocol import classify_ws_message, ws_headers

_LOGGER = logging.getLogger(__name__)
_REFRESH_MIN_INTERVAL = 1.0


class KaadasWsAuthError(Exception):
    """The cloud rejected the token on the WebSocket channel."""


class KaadasWebSocket:
    """Listen for cloud push frames and refresh coordinators in real time."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, coordinators: list) -> None:
        self.hass = hass
        self.entry = entry
        self.coordinators = list(coordinators)
        self._stop = False
        self._task: asyncio.Task | None = None
        self._auth_failed_token: str | None = None
        self._reauth_started = False
        self._last_refresh = 0.0
        self._handshake_warned = False

    def _wifi_sn(self) -> str:
        return str((self.entry.data or {}).get(CONF_WIFI_SN) or "").strip()

    def start(self) -> None:
        settings = {**(self.entry.data or {}), **(self.entry.options or {})}
        if not settings.get(CONF_ENABLE_WS, True):
            _LOGGER.debug("Kaadas WebSocket disabled by configuration")
            return
        if self._task is None or self._task.done():
            self._stop = False
            # Must be a background task: a long-running loop created with
            # async_create_task would block HA's startup/bootstrap phase.
            self._task = self.hass.async_create_background_task(
                self._run(), "kaadas_websocket"
            )

    async def async_stop(self) -> None:
        self._stop = True
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None

    async def _run(self) -> None:
        backoff = WS_RECONNECT_BASE
        while not self._stop:
            token = str((self.entry.data or {}).get(CONF_TOKEN) or "").strip()
            if not token:
                await self._sleep(WS_RECONNECT_MAX)
                continue
            if token == self._auth_failed_token:
                # Wait for reauth to replace the token before trying again.
                await self._sleep(WS_RECONNECT_MAX)
                continue
            try:
                await self._listen(token)
                backoff = WS_RECONNECT_BASE
                self._handshake_warned = False
            except KaadasWsAuthError:
                self._auth_failed_token = token
                self._trigger_reauth()
                backoff = WS_RECONNECT_MAX
            except asyncio.CancelledError:
                raise
            except aiohttp.WSServerHandshakeError as err:
                status = getattr(err, "status", None)
                if not self._handshake_warned:
                    self._handshake_warned = True
                    _LOGGER.warning(
                        "凯迪仕 WebSocket 握手被拒绝（HTTP %s）；当前凭证可能不支持小程序推送通道，已降低重试频率，轮询继续生效",
                        status,
                    )
                _LOGGER.debug("Kaadas WebSocket handshake rejected (HTTP %s); polling continues", status)
                backoff = 300
            except (aiohttp.ClientError, OSError, TimeoutError) as err:
                _LOGGER.debug("Kaadas WebSocket disconnected (%s); polling continues", type(err).__name__)
            except Exception as err:  # noqa: BLE001 - keep the integration alive
                _LOGGER.debug("Kaadas WebSocket error (%s); polling continues", type(err).__name__)
            if self._stop:
                break
            await self._sleep(backoff)
            backoff = min(backoff * 2, WS_RECONNECT_MAX)

    async def _listen(self, token: str) -> None:
        session = async_get_clientsession(self.hass)
        headers = ws_headers(token)
        async with session.ws_connect(WS_URL, headers=headers, heartbeat=None) as ws:
            hb_task = self.hass.async_create_background_task(
                self._heartbeat(ws), "kaadas_websocket_heartbeat"
            )
            _LOGGER.info("Kaadas WebSocket connected; real-time updates active")
            try:
                await self._refresh_all(force=True)
                async for msg in ws:
                    if self._stop:
                        break
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        await self._handle_message(msg.data)
                    elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                        break
            finally:
                hb_task.cancel()
                try:
                    await hb_task
                except asyncio.CancelledError:
                    pass
        _LOGGER.info("Kaadas WebSocket closed; polling remains active")

    async def _heartbeat(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        try:
            while not self._stop:
                await asyncio.sleep(WS_HEARTBEAT_INTERVAL)
                await ws.send_str(WS_HEARTBEAT_PAYLOAD)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - connection loss handled by _run
            pass

    async def _handle_message(self, data: str) -> None:
        kind = classify_ws_message(data, self._wifi_sn())
        if kind == "auth":
            raise KaadasWsAuthError("WebSocket rejected the current token")
        if kind != "refresh":
            return
        await self._refresh_all(force=False)

    async def _refresh_all(self, force: bool = False) -> None:
        now = asyncio.get_running_loop().time()
        if not force and now - self._last_refresh < _REFRESH_MIN_INTERVAL:
            return
        self._last_refresh = now
        if not self.coordinators:
            return
        await asyncio.gather(
            *(coordinator.async_request_refresh() for coordinator in self.coordinators),
            return_exceptions=True,
        )

    def _trigger_reauth(self) -> None:
        if self._reauth_started:
            return
        self._reauth_started = True
        _LOGGER.warning("Kaadas WebSocket token rejected; requesting re-authentication")
        self.hass.async_create_task(
            self.hass.config_entries.async_start_reauth(self.entry.entry_id)
        )

    async def _sleep(self, seconds: int) -> None:
        try:
            await asyncio.sleep(seconds)
        except asyncio.CancelledError:
            raise
