"""DeepSeek 纯 HTTP 客户端。

设计约束（解耦关键）：
  - 此模块不依赖 LangChain，可单独被 router/rag 复用
  - 不抛 LangChain 异常；不感知任何业务概念
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class DeepSeekError(RuntimeError):
    """统一对外异常类型。"""


class DeepSeekClient:
    """对 DeepSeek Chat Completions 的极薄封装。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        s = get_settings()
        self.api_key = api_key or s.deepseek_api_key
        self.base_url = (base_url or s.deepseek_base_url).rstrip("/")
        self.model = model or s.deepseek_model
        self.timeout = timeout or s.deepseek_timeout_seconds

    def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.0,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        """同步调用 DeepSeek。返回原始 JSON。"""
        if not self.api_key:
            raise DeepSeekError("DEEPSEEK_API_KEY 未配置")

        payload: dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if tools:
            payload["tools"] = tools
            if tool_choice is not None:
                payload["tool_choice"] = tool_choice

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                return resp.json()
        except httpx.HTTPError as e:
            logger.exception("DeepSeek 请求失败")
            raise DeepSeekError(str(e)) from e

    def chat_text(
        self,
        messages: list[dict[str, Any]],
        *,
        temperature: float = 0.0,
    ) -> str:
        """便捷封装：只关心一段文本回复。"""
        raw = self.chat_completion(messages, temperature=temperature)
        try:
            return raw["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as e:
            raise DeepSeekError(f"无法解析 DeepSeek 响应: {raw}") from e
