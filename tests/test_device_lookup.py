# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""设备条目查找的纯函数单元测试（不依赖 Home Assistant 运行时）。"""
from __future__ import annotations

import importlib
from pathlib import Path
import sys
import types
import unittest

_COMPONENT = Path(__file__).resolve().parents[1] / "custom_components" / "kaadas"

# coordinator.py imports HA helpers; stub only the symbols needed at import time.
if "homeassistant.helpers.update_coordinator" not in sys.modules:
    _ha = types.ModuleType("homeassistant")
    _ha.__path__ = []
    _core = types.ModuleType("homeassistant.core")
    _core.HomeAssistant = object
    _helpers = types.ModuleType("homeassistant.helpers")
    _helpers.__path__ = []
    _uc = types.ModuleType("homeassistant.helpers.update_coordinator")

    class _DataUpdateCoordinator:
        def __class_getitem__(cls, item):
            return cls

    class _UpdateFailed(Exception):
        pass

    _uc.DataUpdateCoordinator = _DataUpdateCoordinator
    _uc.UpdateFailed = _UpdateFailed
    sys.modules.update({
        "homeassistant": _ha,
        "homeassistant.core": _core,
        "homeassistant.helpers": _helpers,
        "homeassistant.helpers.update_coordinator": _uc,
    })

_PKG = "kaadas_optional_test_pkg"
if _PKG not in sys.modules:
    _pkg = types.ModuleType(_PKG)
    _pkg.__path__ = [str(_COMPONENT)]
    sys.modules[_PKG] = _pkg

coordinator = importlib.import_module(f"{_PKG}.coordinator")


class _ModernRegistry:
    """HA 2026.x+：提供 async_get_device_by_identifier。"""

    def __init__(self, result=None):
        self.result = result
        self.calls = []

    def async_get_device_by_identifier(self, identifier, config_entry_id):
        self.calls.append((identifier, config_entry_id))
        return self.result


class _LegacyRegistry:
    """旧版 HA：只有已弃用的 async_get_device。"""

    def __init__(self, result=None):
        self.result = result
        self.calls = []

    def async_get_device(self, identifiers=None, connections=None):
        self.calls.append(identifiers)
        return self.result


class TestFindDeviceEntry(unittest.TestCase):
    def test_new_api_resolves_by_identifier_and_entry(self):
        registry = _ModernRegistry(result="DEVICE")
        self.assertEqual(
            coordinator.find_device_entry(registry, "kaadas", "entry-1"), "DEVICE"
        )
        self.assertEqual(registry.calls, [(("kaadas", "entry-1"), "entry-1")])

    def test_new_api_no_match(self):
        registry = _ModernRegistry()
        self.assertIsNone(coordinator.find_device_entry(registry, "kaadas", "entry-1"))
        self.assertEqual(len(registry.calls), 1)

    def test_legacy_fallback(self):
        registry = _LegacyRegistry(result="LEGACY")
        self.assertEqual(
            coordinator.find_device_entry(registry, "kaadas", "entry-1"), "LEGACY"
        )
        self.assertEqual(registry.calls, [{("kaadas", "entry-1")}])

    def test_legacy_fallback_no_match(self):
        registry = _LegacyRegistry()
        self.assertIsNone(coordinator.find_device_entry(registry, "kaadas", "entry-1"))


if __name__ == "__main__":
    unittest.main()
