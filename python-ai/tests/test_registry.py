"""tool registry 单测：tool_func_map 必须命中真实函数。"""
from __future__ import annotations

from app.tools.registry import ALL_TOOLS, build_tool_func_map


def test_func_map_covers_all_tools() -> None:
    m = build_tool_func_map(ALL_TOOLS)
    for t in ALL_TOOLS:
        assert t.name in m
        assert callable(m[t.name])


def test_open_roaming_returns_expected_keys() -> None:
    m = build_tool_func_map(ALL_TOOLS)
    out = m["open_roaming"](phone_no="13800001111", country="日本")
    assert out["phone_no"] == "13800001111"
    assert out["country"] == "日本"
    assert "status" in out
