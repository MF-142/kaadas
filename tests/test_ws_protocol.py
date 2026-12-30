# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""WebSocket 协议与记录裁剪纯函数单元测试（不依赖 Home Assistant 运行时）。"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

_COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "kaadas"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, _COMPONENT / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ws_protocol = _load("ws_protocol")


class TestWsHeaders(unittest.TestCase):
    def test_headers(self):
        headers = ws_protocol.ws_headers("  abc.def  ")
        self.assertEqual(headers["Authorization"], "Bearer abc.def")
        self.assertEqual(headers["Ver"], "1")
        self.assertTrue(headers["Timestamp"].isdigit())


class TestClassifyWsMessage(unittest.TestCase):
    def test_heartbeat_text(self):
        self.assertEqual(ws_protocol.classify_ws_message('{"msg":"发送心跳"}'), "heartbeat")

    def test_auth_error(self):
        self.assertEqual(ws_protocol.classify_ws_message('{"code":"401"}'), "auth")

    def test_matching_device_refreshes(self):
        frame = json.dumps({"code": "200", "wifiSN": "SN1", "msg": "Unlock"})
        self.assertEqual(ws_protocol.classify_ws_message(frame, "SN1"), "refresh")

    def test_other_device_ignored(self):
        frame = json.dumps({"code": "200", "wifiSN": "SN2", "msg": "Unlock"})
        self.assertEqual(ws_protocol.classify_ws_message(frame, "SN1"), "ignore")

    def test_no_sn_frame_refreshes(self):
        self.assertEqual(ws_protocol.classify_ws_message('{"code":"200","msg":"iot_property"}', "SN1"), "refresh")

    def test_malformed_frames(self):
        for raw in ("", "   ", "not-json", "[]", "123"):
            self.assertEqual(ws_protocol.classify_ws_message(raw, "SN1"), "ignore")


if __name__ == "__main__":
    unittest.main()
