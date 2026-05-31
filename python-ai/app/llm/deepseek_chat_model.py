"""自定义 LangChain BaseChatModel 包装器（视频核心点之一【V】）。

职责：
  - 把 LangChain 的消息对象转成 DeepSeek 接口需要的 dict
  - 调用 DeepSeekClient
  - 识别 function_call / tool_calls 并通过 tool_func_map 手动执行（视频强调【V】）
  - 把执行结果转回 AIMessage 喂给 agent
"""
from __future__ import annotations

import json
import logging
from typing import Any, Callable, Iterable

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import Field

from app.llm.deepseek_client import DeepSeekClient  # noqa: F401  (用于类型提示与文档说明)

logger = logging.getLogger(__name__)


def _to_deepseek_messages(messages: Iterable[BaseMessage]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        if isinstance(m, SystemMessage):
            out.append({"role": "system", "content": m.content})
        elif isinstance(m, HumanMessage):
            out.append({"role": "user", "content": m.content})
        elif isinstance(m, AIMessage):
            d: dict[str, Any] = {"role": "assistant", "content": m.content or ""}
            tool_calls = m.additional_kwargs.get("tool_calls")
            if tool_calls:
                d["tool_calls"] = tool_calls
            out.append(d)
        elif isinstance(m, ToolMessage):
            out.append(
                {
                    "role": "tool",
                    "tool_call_id": m.tool_call_id,
                    "content": str(m.content),
                }
            )
        else:
            out.append({"role": "user", "content": str(m.content)})
    return out


class DeepSeekChatModel(BaseChatModel):
    """LangChain 兼容的 DeepSeek 聊天模型。

    可选传入 tool_func_map -> 在 _generate 中检测到 tool call 时本地执行，并把结果合成进 AIMessage。
    与视频中"手动接管 function 执行"对齐。

    实现说明：LangChain 0.2.x 内部仍使用 pydantic v1，因此这里用 `Any` 接住
    `client` 与 `tool_func_map`，避免 v1 的"任意类型"校验失败。我们在
    `_generate` 内部仍按 `DeepSeekClient` 的接口契约使用它（duck typing）。
    """

    client: Any = None
    temperature: float = 0.0
    deepseek_tools: list[dict[str, Any]] | None = None
    tool_func_map: Any = Field(default=None)
    auto_execute_tools: bool = True

    class Config:
        # pydantic v1 风格 —— 与 LangChain 0.2 底层一致
        arbitrary_types_allowed = True

    @property
    def _llm_type(self) -> str:
        return "deepseek-chat"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        ds_messages = _to_deepseek_messages(messages)
        raw = self.client.chat_completion(
            ds_messages,
            temperature=self.temperature,
            tools=self.deepseek_tools,
        )

        msg = raw["choices"][0]["message"]
        content = msg.get("content") or ""
        tool_calls = msg.get("tool_calls") or []
        additional_kwargs: dict[str, Any] = {}

        # 视频强调：手动接管 function 执行
        if tool_calls and self.auto_execute_tools and self.tool_func_map:
            executed = []
            for tc in tool_calls:
                fn = tc.get("function", {})
                name = fn.get("name", "")
                raw_args = fn.get("arguments", "{}")
                try:
                    args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                except json.JSONDecodeError:
                    args = {}
                func = self.tool_func_map.get(name)
                if func is None:
                    result = f"未知工具: {name}"
                else:
                    try:
                        result = func(**args) if isinstance(args, dict) else func(args)
                    except Exception as e:  # noqa: BLE001
                        logger.exception("工具执行失败 name=%s", name)
                        result = f"执行失败: {e}"
                executed.append({"name": name, "args": args, "result": str(result)})

            # 把工具结果合并回 content，便于一次性返回（Agent 层会再加工）
            content = (content + "\n" if content else "") + json.dumps(
                {"tool_executions": executed}, ensure_ascii=False
            )
            additional_kwargs["tool_calls"] = tool_calls
            additional_kwargs["tool_executions"] = executed

        ai_msg = AIMessage(content=content, additional_kwargs=additional_kwargs)
        return ChatResult(generations=[ChatGeneration(message=ai_msg)])
