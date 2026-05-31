"""工单执行 Agent —— 组合 LangChain Agent + 自封装 DeepSeek 模型 + 本地工具表。

设计要点（与视频一致）：
  - 模型层用 DeepSeekChatModel（继承 BaseChatModel）【V】
  - 工具用 @tool 装饰器声明【V】
  - 工具 schema 由 tool_schema.tool_to_deepseek_schema 转换【V】
  - tool_func_map 在自定义 _generate 中被消费，函数由作者自己执行【V】
  - Agent 类型 OPENAI_FUNCTIONS【V】

对外只暴露 run(question) -> (answer, ToolCall[])。
"""
from __future__ import annotations

import json
import logging
from typing import Any

from langchain_core.tools import StructuredTool

from app.agent.tool_schema import tools_to_deepseek_schemas
from app.llm.deepseek_chat_model import DeepSeekChatModel
from app.llm.deepseek_client import DeepSeekClient, DeepSeekError
from app.schemas.chat import ToolCall
from app.tools.registry import ALL_TOOLS, build_tool_func_map

logger = logging.getLogger(__name__)


class FlowAgent:
    def __init__(
        self,
        llm_client: DeepSeekClient,
        tools: list[StructuredTool] | None = None,
    ) -> None:
        self._llm_client = llm_client
        self._tools = tools or ALL_TOOLS
        self._tool_func_map = build_tool_func_map(self._tools)
        self._deepseek_schemas = tools_to_deepseek_schemas(self._tools)

    def _build_chat_model(self) -> DeepSeekChatModel:
        return DeepSeekChatModel(
            client=self._llm_client,
            temperature=0.0,
            deepseek_tools=self._deepseek_schemas,
            tool_func_map=self._tool_func_map,
            auto_execute_tools=True,
        )

    def run(self, question: str) -> tuple[str, list[ToolCall]]:
        """执行一次工单问答。

        当前 POC 走"单轮 function call"模式，对齐视频里"作者手动执行函数"的思路。
        多轮 ReAct 留作未来扩展，参见 docs/design.md §10。
        """
        from langchain_core.messages import HumanMessage, SystemMessage

        chat_model = self._build_chat_model()

        system = SystemMessage(
            content=(
                "你是电信 CRM 智能客服。如果用户希望系统执行业务动作，请优先调用工具。"
                "调用工具后，请给出对用户简洁友好的中文回复。"
            )
        )
        human = HumanMessage(content=question)

        try:
            result = chat_model.invoke([system, human])
        except DeepSeekError as e:
            logger.exception("FlowAgent 调用失败")
            return (f"执行失败: {e}", [])

        tool_executions: list[dict[str, Any]] = result.additional_kwargs.get(
            "tool_executions", []
        )

        tool_calls = [
            ToolCall(name=t["name"], args=t.get("args", {}) or {}, result=t.get("result", ""))
            for t in tool_executions
        ]

        # 让模型基于工具执行结果再生成一段自然语言反馈
        answer = self._summarize(question, tool_calls)
        return answer, tool_calls

    def _summarize(self, question: str, tool_calls: list[ToolCall]) -> str:
        if not tool_calls:
            # 模型未调工具，则直接把首轮 content 当回答（已在 _generate 内合成）
            return "已收到您的请求，但暂未匹配到合适的业务工具，请补充更多信息。"
        bullets = "\n".join(
            f"- {tc.name}: {tc.result}" for tc in tool_calls
        )
        try:
            return self._llm_client.chat_text(
                [
                    {
                        "role": "system",
                        "content": "你是电信 CRM 智能客服。请用中文一两句话向用户简洁总结工具执行结果，不要透露字段名。",
                    },
                    {
                        "role": "user",
                        "content": f"用户原始请求：{question}\n工具执行结果：\n{bullets}",
                    },
                ],
                temperature=0.0,
            )
        except DeepSeekError:
            return "已为您处理：\n" + json.dumps(
                [tc.model_dump() for tc in tool_calls], ensure_ascii=False, indent=2
            )
