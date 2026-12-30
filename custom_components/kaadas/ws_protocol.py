# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""Pure WebSocket protocol helpers; no Home Assistant or network dependencies."""
from __future__ import annotations

import json
import time

WS_AUTH_CODE = "401"


def ws_headers(token: str) -> dict[str, str]:
    """Build the handshake headers for the Kaadas cloud WebSocket."""
    return {
        "Authorization": f"Bearer {token.strip()}",
        "Ver": "1",
        "Timestamp": str(int(time.time() * 1000)),
    }


def classify_ws_message(data: str, wifi_sn: str = "") -> str:
    """Classify a text frame without logging or exposing credentials.

    Returns one of: 'auth', 'heartbeat', 'ignore', 'refresh'.
    """
    if not isinstance(data, str) or not data.strip():
        return "ignore"
    if "发送心跳" in data:
        return "heartbeat"
    try:
        msg = json.loads(data)
    except (json.JSONDecodeError, TypeError):
        return "ignore"
    if not isinstance(msg, dict):
        return "ignore"
    if str(msg.get("code") or "") == WS_AUTH_CODE:
        return "auth"
    sn = str(msg.get("wifiSN") or msg.get("esn") or "").strip()
    if sn and wifi_sn and sn != str(wifi_sn).strip():
        return "ignore"
    return "refresh"
