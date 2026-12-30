# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
from __future__ import annotations

DOMAIN = "kaadas"

CONF_TOKEN = "token"
CONF_WIFI_SN = "wifi_sn"
CONF_UID = "uid"
CONF_POLL_INTERVAL_EVENT = "poll_interval_event"
CONF_POLL_INTERVAL_INFO = "poll_interval_info"
CONF_USER_AGENT = "user_agent"
CONF_PHONE_NAME = "phone_name"

API_BASE_URL = "https://app.kaadas.com:34000"
EVENT_ENDPOINT = "/app/record/operation/list"
DOORBELL_ENDPOINT = "/app/record/operation/visit"
DEVICE_INFO_ENDPOINT = "/app/user/findAllBindDevice"
ALARM_ENDPOINT = "/app/record/operation/alarm"

# 小程序云端 WebSocket：可选实时加速通道，仅在填写小程序凭证后启用，失败自动回落轮询。
WS_URL = "wss://miniws-cn.kaadas.com/ws/api/"
WS_HEARTBEAT_INTERVAL = 10
WS_HEARTBEAT_PAYLOAD = '{"msg":"发送心跳"}'
WS_RECONNECT_BASE = 5
WS_RECONNECT_MAX = 60
CONF_ENABLE_WS = "enable_ws"
CONF_MINIAPP_TOKEN = "miniapp_token"
CONF_MINIAPP_OPENID = "miniapp_openid"
CONF_MINIAPP_PHONE = "miniapp_phone"
CONF_MINIAPP_OPENID_TOKEN = "miniapp_open_id_token"
MINIAPP_BASE_URL = "https://miniapp-cn.kaadas.com"
MINIAPP_LOGIN_ENDPOINT = "/user/login"
MINIAPP_USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) "
    "AppleWebKit/605.1.15 MicroMessenger MiniProgram"
)

DEFAULT_INTERVALS = {"poll_interval_event": 5, "poll_interval_alarm": 5, "poll_interval_doorbell": 10, "poll_interval_info": 14400}
