# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""Optional mini-program credential exchange for the cloud WebSocket channel.

The mini-program login is never required for normal door-lock operation; it is
only used when the user explicitly configures optional mini-program credentials
to enable real-time push alongside the existing App polling.
"""
from __future__ import annotations

from typing import Any

import aiohttp

from .const import (
    MINIAPP_BASE_URL,
    MINIAPP_LOGIN_ENDPOINT,
    MINIAPP_USER_AGENT,
)


class MiniAppLoginError(Exception):
    """The mini-program login endpoint rejected the supplied credentials."""


def normalize_phone(phone: str) -> str:
    """Return the mainland-prefixed phone number expected by the endpoint."""
    tel = str(phone or "").strip()
    if tel and not tel.startswith("86"):
        return "86" + tel
    return tel


def miniapp_login_request(
    openid: str, phone: str, open_id_token: str = ""
) -> dict[str, Any]:
    """Build the independent mini-program login request (pure function)."""
    headers = {
        "Accept": "*/*",
        "Content-Type": "application/json",
        "User-Agent": MINIAPP_USER_AGENT,
        "reqSource": "miniProgram",
        "lang": "zh_CN",
        "clientOSVersion": "iOS 18.5",
        "terminalName": "iPhone",
        "terminalModel": "iPhone",
    }
    token = str(open_id_token or "").strip()
    if token:
        headers["openIdToken"] = token
    return {
        "url": f"{MINIAPP_BASE_URL}{MINIAPP_LOGIN_ENDPOINT}",
        "json": {"tel": normalize_phone(phone), "openId": str(openid or "").strip()},
        "headers": headers,
    }


def parse_miniapp_login(payload: Any) -> dict[str, Any]:
    """Validate the login response and return its ``data`` object."""
    if not isinstance(payload, dict):
        raise MiniAppLoginError("小程序登录返回格式异常")
    if str(payload.get("code") or "") != "200":
        message = str(payload.get("msg") or payload.get("message") or "小程序登录失败")
        raise MiniAppLoginError(f"{message}（code={payload.get('code')}）")
    data = payload.get("data")
    return data if isinstance(data, dict) else {}


def miniapp_token_from_data(data: dict[str, Any]) -> str:
    """Extract the Bearer token used by the mini-program WebSocket."""
    for key in ("token", "appUserToken", "app_user_token"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


async def async_exchange_miniapp_token(
    session: aiohttp.ClientSession,
    openid: str,
    phone: str,
    open_id_token: str = "",
) -> str:
    """Exchange optional mini-program credentials for a WebSocket token."""
    request = miniapp_login_request(openid, phone, open_id_token)
    try:
        async with session.post(
            request["url"],
            json=request["json"],
            headers=request["headers"],
            timeout=aiohttp.ClientTimeout(total=20),
        ) as resp:
            resp.raise_for_status()
            payload = await resp.json(content_type=None)
    except (aiohttp.ClientError, ValueError) as err:
        raise MiniAppLoginError(f"小程序登录请求失败：{type(err).__name__}") from err
    return miniapp_token_from_data(parse_miniapp_login(payload))
