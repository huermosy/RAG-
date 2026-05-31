"""【V】 LangChain Tool -> DeepSeek function call JSON Schema 转换器。

视频明确：作者写了"工具定义转换器"，把 LangChain 的工具对象转成符合 DeepSeek
规范的 JSON Schema，确保模型能够识别工具参数与结构。
"""
from __future__ import annotations

from typing import Any

from langchain_core.tools import StructuredTool


def _pydantic_to_jsonschema(model_cls: Any) -> dict[str, Any]:
    """兼容 pydantic v1 / v2 的 schema 输出。"""
    if hasattr(model_cls, "model_json_schema"):
        return model_cls.model_json_schema()
    if hasattr(model_cls, "schema"):
        return model_cls.schema()
    return {"type": "object", "properties": {}}


def tool_to_deepseek_schema(t: StructuredTool) -> dict[str, Any]:
    schema = _pydantic_to_jsonschema(t.args_schema) if t.args_schema else {
        "type": "object",
        "properties": {},
    }

    # DeepSeek 与 OpenAI 一致的 function schema 结构
    return {
        "type": "function",
        "function": {
            "name": t.name,
            "description": t.description or "",
            "parameters": {
                "type": "object",
                "properties": schema.get("properties", {}),
                "required": schema.get("required", []),
            },
        },
    }


def tools_to_deepseek_schemas(tools: list[StructuredTool]) -> list[dict[str, Any]]:
    return [tool_to_deepseek_schema(t) for t in tools]
