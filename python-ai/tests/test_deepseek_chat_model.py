"""DeepSeekChatModel 单测：验证手动 tool 执行的关键逻辑。"""
from __future__ import annotations

from unittest.mock import MagicMock

from langchain_core.messages import HumanMessage

from app.llm.deepseek_chat_model import DeepSeekChatModel


def _make_raw_with_tool_call() -> dict:
    return {
        "choices": [
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": "open_roaming",
                                "arguments": '{"phone_no":"13800001111","country":"日本"}',
                            },
                        }
                    ],
                }
            }
        ]
    }


def test_tool_call_is_executed_locally() -> None:
    client = MagicMock()
    client.chat_completion.return_value = _make_raw_with_tool_call()

    calls = {}

    def fake_open_roaming(phone_no: str, country: str) -> str:
        calls["args"] = (phone_no, country)
        return f"ok-{phone_no}-{country}"

    model = DeepSeekChatModel(
        client=client,
        tool_func_map={"open_roaming": fake_open_roaming},
        deepseek_tools=[],
    )
    result = model.invoke([HumanMessage(content="开通日本漫游 13800001111")])

    assert calls["args"] == ("13800001111", "日本")
    execs = result.additional_kwargs.get("tool_executions")
    assert execs and execs[0]["name"] == "open_roaming"
    assert "ok-13800001111-日本" in execs[0]["result"]


def test_no_tool_calls_returns_plain_content() -> None:
    client = MagicMock()
    client.chat_completion.return_value = {
        "choices": [{"message": {"content": "你好"}}]
    }
    model = DeepSeekChatModel(client=client)
    result = model.invoke([HumanMessage(content="hi")])
    assert result.content == "你好"
