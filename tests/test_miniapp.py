# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""可选小程序凭证客户端纯函数单元测试（不依赖 Home Assistant 运行时）。"""
from __future__ import annotations

import importlib
from pathlib import Path
import sys
import types
import unittest

_COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "kaadas"

# Pure-function tests run without aiohttp installed; provide a minimal stub.
if "aiohttp" not in sys.modules:
    _aiohttp = types.ModuleType("aiohttp")

    class ClientError(Exception):
        pass

    class ClientTimeout:
        def __init__(self, total=None):
            self.total = total

    _aiohttp.ClientError = ClientError
    _aiohttp.ClientTimeout = ClientTimeout
    sys.modules["aiohttp"] = _aiohttp

_PKG = "kaadas_optional_test_pkg"
if _PKG not in sys.modules:
    _pkg = types.ModuleType(_PKG)
    _pkg.__path__ = [str(_COMPONENT)]
    sys.modules[_PKG] = _pkg


def _load(name: str):
    return importlib.import_module(f"{_PKG}.{name}")


miniapp_client = _load("miniapp_client")
const = _load("const")


class TestMiniAppLoginRequest(unittest.TestCase):
    def test_normalize_phone(self):
        self.assertEqual(miniapp_client.normalize_phone("13800138000"), "8613800138000")
        self.assertEqual(miniapp_client.normalize_phone("8613800138000"), "8613800138000")
        self.assertEqual(miniapp_client.normalize_phone("  "), "")

    def test_request_without_open_id_token(self):
        req = miniapp_client.miniapp_login_request(" open-id ", "13800138000")
        self.assertEqual(req["url"], "https://miniapp-cn.kaadas.com/user/login")
        self.assertEqual(req["json"], {"tel": "8613800138000", "openId": "open-id"})
        self.assertEqual(req["headers"]["reqSource"], "miniProgram")
        self.assertNotIn("openIdToken", req["headers"])

    def test_request_with_open_id_token(self):
        req = miniapp_client.miniapp_login_request("oid", "8613800138000", " oid-token ")
        self.assertEqual(req["headers"]["openIdToken"], "oid-token")


class TestParseMiniAppLogin(unittest.TestCase):
    def test_success(self):
        data = miniapp_client.parse_miniapp_login({"code": "200", "data": {"token": "t1"}})
        self.assertEqual(data, {"token": "t1"})

    def test_non_200(self):
        with self.assertRaises(miniapp_client.MiniAppLoginError):
            miniapp_client.parse_miniapp_login({"code": "444", "msg": "凭证失效"})

    def test_invalid_payload(self):
        with self.assertRaises(miniapp_client.MiniAppLoginError):
            miniapp_client.parse_miniapp_login(None)

    def test_token_keys(self):
        self.assertEqual(miniapp_client.miniapp_token_from_data({"token": "  abc "}), "abc")
        self.assertEqual(miniapp_client.miniapp_token_from_data({"appUserToken": "def"}), "def")
        self.assertEqual(miniapp_client.miniapp_token_from_data({}), "")


class TestOptionalConstants(unittest.TestCase):
    def test_miniapp_keys_defined(self):
        for key in (
            const.CONF_MINIAPP_TOKEN,
            const.CONF_MINIAPP_OPENID,
            const.CONF_MINIAPP_PHONE,
            const.CONF_MINIAPP_OPENID_TOKEN,
            const.CONF_ENABLE_WS,
        ):
            self.assertTrue(isinstance(key, str) and key)


if __name__ == "__main__":
    unittest.main()
