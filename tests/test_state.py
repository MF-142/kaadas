# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 lin (MF-142)
# See LICENSE and NOTICE for license and attribution details.
"""纯函数与事件状态机单元测试（不依赖 Home Assistant 运行时）。"""
from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

# 直接加载纯逻辑模块，避免导入集成 __init__.py 时对 Home Assistant 运行时的依赖。
_STATE_PATH = Path(__file__).resolve().parents[1] / "custom_components" / "kaadas" / "state.py"
_SPEC = importlib.util.spec_from_file_location("kaadas_state", _STATE_PATH)
state = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(state)

EventState = state.EventState
inside_match_name = state.inside_match_name
is_inside = state.is_inside
lock_action = state.lock_action
match_member = state.match_member
record_key = state.record_key
timestamp = state.timestamp

MEMBERS = [
    {"id": "m1", "name": "爸爸", "match_name": "爸爸", "match_mode": "exact", "feedback": True, "notify": True},
    {"id": "m2", "name": "家人", "match_name": "张", "match_mode": "contains", "feedback": True, "notify": False},
]
SETTINGS = {"inside_match_name": "编号106", "inside_name": "内门把手"}


def rec(text: str, time: str, nickname: str = "", event_id: int | None = None) -> dict:
    row = {"time": time, "textContent": text, "userNickname": nickname}
    if event_id is not None:
        row["eventId"] = event_id
    return row


class TestStateHelpers(unittest.TestCase):
    def test_timestamp_units(self):
        self.assertEqual(timestamp(1700000000), 1700000000)
        self.assertEqual(timestamp(1700000000000), 1700000000)
        self.assertEqual(timestamp(1700000000000000), 1700000000)
        self.assertEqual(timestamp("2023-11-14T22:13:20+00:00"), 1700000000)
        self.assertIsNone(timestamp(None))
        self.assertIsNone(timestamp(0))
        self.assertIsNone(timestamp("not-a-time"))

    def test_lock_action(self):
        self.assertEqual(lock_action(rec("门已上锁", "2023-11-14T22:13:20+00:00")), "locked")
        self.assertEqual(lock_action(rec("开锁成功", "2023-11-14T22:13:20+00:00")), "unlocked")
        self.assertIsNone(lock_action(rec("开锁失败", "2023-11-14T22:13:20+00:00")))
        self.assertIsNone(lock_action(rec("尝试开锁", "2023-11-14T22:13:20+00:00")))
        self.assertIsNone(lock_action(rec("异常报警：疑似撬锁", "2023-11-14T22:13:20+00:00")))

    def test_inside_and_member_matching(self):
        self.assertEqual(inside_match_name({"inside_code": "106"}), "编号106")
        self.assertEqual(inside_match_name(SETTINGS), "编号106")
        self.assertTrue(is_inside({"userNickname": "编号106"}, SETTINGS))
        self.assertIsNone(match_member({"userNickname": "编号106"}, MEMBERS, SETTINGS))
        self.assertEqual(match_member({"userNickname": "爸爸"}, MEMBERS, SETTINGS)["id"], "m1")
        self.assertEqual(match_member({"userNickname": "张三"}, MEMBERS, SETTINGS)["id"], "m2")

    def test_record_key(self):
        row = rec("开锁成功", "2023-11-14T22:13:20+00:00", "爸爸", 1)
        self.assertEqual(record_key(row, 1700000000), record_key(row, 1700000000))
        self.assertNotEqual(record_key(row, 1700000000), record_key({**row, "eventId": 2}, 1700000000))


class TestEventState(unittest.TestCase):
    def test_operations_cold_start_and_member_feedback(self):
        engine = EventState()
        t1 = "2023-11-14T22:15:00+00:00"  # 1700000100
        t2 = "2023-11-14T22:16:40+00:00"  # 1700000200
        t3 = "2023-11-14T22:17:00+00:00"  # 1700000220
        unlock1 = rec("开锁成功", t1, "爸爸", 1)
        lock = rec("门已上锁", t2, "", 2)
        unlock2 = rec("开锁成功", t3, "爸爸", 3)

        # 冷启动只建立基线，不重放历史开门也不标记成员反馈。
        self.assertEqual(engine.operations([unlock1], MEMBERS, 1700000100, SETTINGS), [])
        self.assertTrue(engine.data["unlocked"])
        self.assertNotIn("m1", engine.data["members"])

        # 重复轮询相同记录不重复发事件；上锁会重置总体状态。
        self.assertEqual(engine.operations([unlock1, lock], MEMBERS, 1700000200, SETTINGS), [])
        self.assertFalse(engine.data["unlocked"])
        self.assertFalse(engine.data["members"].get("m1", {}).get("active", False))

        # 新的成员开门事件应触发开门反馈。
        events = engine.operations([unlock1, lock, unlock2], MEMBERS, 1700000220, SETTINGS)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["type"], "kaadas_member_return")
        self.assertEqual(events[0]["member_id"], "m1")
        self.assertTrue(events[0]["notify"])

    def test_operations_future_only_records_establish_baseline(self):
        engine = EventState()
        future = [rec("开锁成功", "2023-11-14T23:00:00+00:00", "爸爸", 1)]
        self.assertEqual(engine.operations(future, MEMBERS, 1700000100, SETTINGS), [])
        self.assertIsNotNone(engine.data.get("operation"))
        self.assertFalse(engine.data["unlocked"])

    def test_alarms_cold_start_and_new_warning(self):
        engine = EventState()
        first = rec("门锁异常", "2023-11-14T22:15:00+00:00", "", 11)
        second = rec("低电量预警", "2023-11-14T22:16:40+00:00", "", 12)

        self.assertEqual(engine.alarms([first], 1700000100), [])
        self.assertEqual(engine.alarms([first], 1700000200), [])
        events = engine.alarms([first, second], 1700000200)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["type"], "kaadas_alarm")
        self.assertEqual(events[0]["text_content"], "低电量预警")


if __name__ == "__main__":
    unittest.main()
