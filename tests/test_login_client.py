# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""认证客户端纯函数单元测试（不依赖 aiohttp / cryptography / Home Assistant）。"""
from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path

# 仅注入登录流程纯函数所需的最小模块桩，避免导入第三方网络库。
if "yarl" not in sys.modules:
    yarl = types.ModuleType("yarl")
    yarl.URL = lambda value: value
    sys.modules["yarl"] = yarl
if "aiohttp" not in sys.modules:
    aiohttp = types.ModuleType("aiohttp")
    aiohttp.CookieJar = object
    aiohttp.ClientSession = object
    aiohttp.ClientTimeout = lambda **kwargs: kwargs
    aiohttp.ClientError = Exception
    sys.modules["aiohttp"] = aiohttp
if "cryptography" not in sys.modules:
    cryptography = types.ModuleType("cryptography")
    hazmat = types.ModuleType("cryptography.hazmat")
    primitives = types.ModuleType("cryptography.hazmat.primitives")
    hashes = types.ModuleType("cryptography.hazmat.primitives.hashes")
    serialization = types.ModuleType("cryptography.hazmat.primitives.serialization")
    asymmetric = types.ModuleType("cryptography.hazmat.primitives.asymmetric")
    padding = types.ModuleType("cryptography.hazmat.primitives.asymmetric.padding")
    rsa = types.ModuleType("cryptography.hazmat.primitives.asymmetric.rsa")
    hashes.SHA1 = lambda: None
    hashes.SHA256 = lambda: None
    serialization.load_der_public_key = lambda data: None
    padding.PKCS1v15 = lambda: None
    padding.OAEP = lambda **kwargs: None
    padding.MGF1 = lambda algorithm: None
    rsa.RSAPublicKey = type("RSAPublicKey", (), {})
    cryptography.hazmat = hazmat
    hazmat.primitives = primitives
    primitives.hashes = hashes
    primitives.serialization = serialization
    primitives.asymmetric = asymmetric
    asymmetric.padding = padding
    asymmetric.rsa = rsa
    sys.modules.update({
        "cryptography": cryptography,
        "cryptography.hazmat": hazmat,
        "cryptography.hazmat.primitives": primitives,
        "cryptography.hazmat.primitives.hashes": hashes,
        "cryptography.hazmat.primitives.serialization": serialization,
        "cryptography.hazmat.primitives.asymmetric": asymmetric,
        "cryptography.hazmat.primitives.asymmetric.padding": padding,
        "cryptography.hazmat.primitives.asymmetric.rsa": rsa,
    })

_PATH = Path(__file__).resolve().parents[1] / "custom_components" / "kaadas" / "login_client.py"
_SPEC = importlib.util.spec_from_file_location("kaadas_login_client", _PATH)
login_client = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = login_client
_SPEC.loader.exec_module(login_client)

is_challenge_response = login_client.is_challenge_response
normalize_account = login_client.normalize_account
parse_response = login_client.parse_response
ProtocolError = login_client.ProtocolError


class TestNormalizeAccount(unittest.TestCase):
    def test_auto86_only_for_11_digit_mainland_mobile(self):
        self.assertEqual(normalize_account("13800138000", "auto86"), "8613800138000")
        self.assertEqual(normalize_account(" 13800138000 ", "auto86"), "8613800138000")
        self.assertEqual(normalize_account("8613800138000", "auto86"), "8613800138000")
        self.assertEqual(normalize_account("user@example.com", "auto86"), "user@example.com")

    def test_as_entered_never_modifies(self):
        self.assertEqual(normalize_account("13800138000", "as_entered"), "13800138000")
        self.assertEqual(normalize_account("8613800138000", "as_entered"), "8613800138000")

    def test_invalid_mode_raises(self):
        with self.assertRaises(ProtocolError):
            normalize_account("13800138000", "unknown")


class TestParseResponse(unittest.TestCase):
    def test_success(self):
        outcome = parse_response({"code": "200", "msg": "success", "data": {"token": "t", "uid": "u"}})
        self.assertTrue(outcome.ok)
        self.assertEqual(outcome.token, "t")
        self.assertEqual(outcome.uid, "u")
        self.assertFalse(outcome.challenge_needed)

    def test_challenge_detected_by_message(self):
        outcome = parse_response({"code": "101", "msg": "请输入图形验证码"})
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.code, "101")
        self.assertTrue(outcome.challenge_needed)

    def test_code_101_without_captcha_hint_is_not_challenge(self):
        outcome = parse_response({"code": "101", "msg": "账号或密码错误"})
        self.assertFalse(outcome.ok)
        self.assertFalse(outcome.challenge_needed)

    def test_sensitive_message_is_masked(self):
        outcome = parse_response({"code": "401", "msg": "token invalid, please check password"})
        self.assertEqual(outcome.message, "服务端认证提示（详情已隐藏）")
        self.assertEqual(outcome.code, "401")


if __name__ == "__main__":
    unittest.main()
