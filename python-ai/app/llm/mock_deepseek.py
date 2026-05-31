"""Mock DeepSeek 客户端 —— 不联网，按规则返回。

设计原则：
- 接口签名与 DeepSeekClient 完全一致（duck typing）
- 路由场景：根据 user 消息中的关键词判定 FAQ / flow / unknown
- RAG 场景：把"参考资料"片段抽出来直接回灌成回答
- Function call 场景：根据用户问题命中工具，伪造一个 tool_calls 响应

启用方式：环境变量 LLM_MODE=mock
"""
from __future__ import annotations

import json
import logging
import random
import re
from typing import Any

logger = logging.getLogger(__name__)


_ROAMING_COUNTRY_PATTERNS = [
    "日本", "韩国", "美国", "英国", "法国", "德国", "新加坡", "泰国",
    "马来西亚", "澳大利亚", "加拿大", "意大利", "西班牙",
]

_PHONE_RE = re.compile(r"1[3-9]\d{9}")


def _extract_phone(text: str) -> str:
    m = _PHONE_RE.search(text)
    return m.group(0) if m else "13800001111"


def _extract_country(text: str) -> str:
    for c in _ROAMING_COUNTRY_PATTERNS:
        if c in text:
            return c
    return "日本"


class MockDeepSeekClient:
    """与 DeepSeekClient 同接口的 mock 实现。"""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.api_key = "mock"
        self.model = "mock-deepseek"

    # -------- 路由场景 --------
    def _route_label(self, user_text: str) -> str:
        t = user_text.lower()
        stripped = user_text.strip()

        # 空 / 纯标点 / 单字 → unknown
        if not stripped:
            return "unknown"
        # 去掉中英文常见标点和空白后若长度不足 2，视为无意义输入
        _punct = "，。！？、；：,.!?;:~`·…—-_/\\\"'()[]{}（）【】《》 \t\r\n"
        meaningful = "".join(ch for ch in stripped if ch not in _punct)
        if len(meaningful) < 2:
            return "unknown"

        flow_kw = ["帮我", "开通", "办理", "变更", "充值", "投诉", "提交", "查询余额", "查余额"]
        faq_kw = ["怎么", "如何", "是什么", "什么意思", "?", "？", "多少", "为什么"]
        if any(k in user_text for k in flow_kw):
            return "flow"
        if any(k in t for k in faq_kw) or any(k in user_text for k in faq_kw):
            return "FAQ"
        # 默认走 FAQ，让短问句也能进 RAG
        return "FAQ"

    # -------- 工具调用场景 --------
    def _maybe_tool_calls(self, user_text: str) -> list[dict[str, Any]]:
        t = user_text
        calls: list[dict[str, Any]] = []

        def _mk(name: str, args: dict[str, Any]) -> dict[str, Any]:
            return {
                "id": f"call_{random.randint(1000, 9999)}",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
            }

        if "漫游" in t or "roaming" in t.lower():
            calls.append(_mk("open_roaming", {
                "phone_no": _extract_phone(t),
                "country": _extract_country(t),
            }))
        elif "余额" in t:
            calls.append(_mk("query_balance", {"phone_no": _extract_phone(t)}))
        elif "流量" in t:
            calls.append(_mk("query_data_usage", {"phone_no": _extract_phone(t)}))
        elif "套餐" in t and ("变更" in t or "换" in t or "改" in t):
            calls.append(_mk("change_package", {
                "phone_no": _extract_phone(t),
                "package_id": "PKG_5G_199",
            }))
        elif "投诉" in t:
            calls.append(_mk("submit_complaint_ticket", {
                "phone_no": _extract_phone(t),
                "content": t,
            }))
        return calls

    # -------- 主接口（与 DeepSeekClient 一致） --------
    def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.0,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        # 找出 system / user
        sys_text = next((m.get("content", "") for m in messages if m.get("role") == "system"), "")
        user_text = next((m.get("content", "") for m in messages[::-1] if m.get("role") == "user"), "")

        # 路由：system prompt 里包含"意图路由器"特征
        if "意图路由" in sys_text or "FAQ" in sys_text and "flow" in sys_text and "unknown" in sys_text:
            label = self._route_label(user_text)
            return {"choices": [{"message": {"role": "assistant", "content": label}}]}

        # 工具调用：调用方传了 tools
        if tools:
            tc = self._maybe_tool_calls(user_text)
            if tc:
                return {"choices": [{"message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": tc,
                }}]}
            return {"choices": [{"message": {
                "role": "assistant",
                "content": "(mock) 未识别到需要调用的工具。",
            }}]}

        # RAG：system 里包含"参考资料"
        if "参考资料" in user_text or "参考资料" in sys_text:
            # 抽取第一条参考资料里的"答案："片段作为回答
            m = re.search(r"答案：([^\n]+)", user_text)
            if m:
                return {"choices": [{"message": {
                    "role": "assistant",
                    "content": f"(mock LLM 回复)\n{m.group(1).strip()}",
                }}]}
            return {"choices": [{"message": {
                "role": "assistant",
                "content": "(mock LLM 回复) 已收到您的问题。",
            }}]}

        # 总结类（FlowAgent._summarize）
        return {"choices": [{"message": {
            "role": "assistant",
            "content": "(mock LLM 回复) 已为您处理相关业务，详细结果见 tool_calls。",
        }}]}

    def chat_text(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.0,
    ) -> str:
        raw = self.chat_completion(messages, temperature=temperature)
        return raw["choices"][0]["message"]["content"] or ""
