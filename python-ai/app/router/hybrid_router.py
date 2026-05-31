"""hybrid_router —— 视频明确实现【V】。

职责：让大模型把用户问题分类为 FAQ / flow / unknown。
约束：温度=0；输出 strip().lower()；只认 FAQ / flow。
"""
from __future__ import annotations

import logging

from app.llm.deepseek_client import DeepSeekClient, DeepSeekError
from app.schemas.chat import Route

logger = logging.getLogger(__name__)

# 【D】Prompt 文本：视频只给出规则，文本由本项目按规则最小化撰写
_ROUTER_SYSTEM_PROMPT = """你是一个电信客服系统的意图路由器。请根据用户的发言判断属于哪一类：
- 如果用户是在"问问题"（询问信息、咨询说明、查询资料），输出: FAQ
- 如果用户是在"让系统做事"（执行业务动作，例如开通业务、提交工单、变更套餐），输出: flow
- 如果你无法判断，输出: unknown

严格只输出一个英文单词，全部小写或保持 FAQ 大写，不要任何额外内容、标点或解释。"""


class HybridRouter:
    """大模型驱动的意图路由器。"""

    def __init__(self, llm: DeepSeekClient) -> None:
        self._llm = llm

    def classify(self, question: str) -> Route:
        try:
            raw = self._llm.chat_text(
                [
                    {"role": "system", "content": _ROUTER_SYSTEM_PROMPT},
                    {"role": "user", "content": question},
                ],
                temperature=0.0,
            )
        except DeepSeekError as e:
            logger.warning("路由模型调用失败，降级为 unknown: %s", e)
            return Route.UNKNOWN
        return self._normalize(raw)

    @staticmethod
    def _normalize(raw: str) -> Route:
        """视频明确的归一化逻辑：strip + lower，仅认 FAQ / flow。"""
        text = (raw or "").strip().lower()
        if text == "faq":
            return Route.FAQ
        if text == "flow":
            return Route.FLOW
        return Route.UNKNOWN
