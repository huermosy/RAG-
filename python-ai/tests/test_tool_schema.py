"""tool_schema 转换器单测：保证生成的结构符合 DeepSeek/OpenAI function 规范。"""
from __future__ import annotations

from app.agent.tool_schema import tool_to_deepseek_schema, tools_to_deepseek_schemas
from app.tools.registry import ALL_TOOLS, open_roaming


def test_single_tool_schema_shape() -> None:
    schema = tool_to_deepseek_schema(open_roaming)
    assert schema["type"] == "function"
    fn = schema["function"]
    assert fn["name"] == "open_roaming"
    assert isinstance(fn["description"], str) and fn["description"]
    params = fn["parameters"]
    assert params["type"] == "object"
    props = params["properties"]
    assert "phone_no" in props
    assert "country" in props
    assert set(params["required"]) >= {"phone_no", "country"}


def test_all_tools_convert() -> None:
    schemas = tools_to_deepseek_schemas(ALL_TOOLS)
    assert len(schemas) == len(ALL_TOOLS)
    names = {s["function"]["name"] for s in schemas}
    assert {
        "query_balance",
        "query_data_usage",
        "open_roaming",
        "change_package",
        "submit_complaint_ticket",
    } == names
