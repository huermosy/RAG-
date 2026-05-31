"""工具注册中心 —— 视频明确：维护 tool_func_map【V】。

设计：
  - 用 LangChain 的 @tool 装饰器声明（视频提到【V】）
  - 用 tool_func_map: dict[str, Callable] 做"函数名 -> 真实函数"的映射
  - 让 DeepSeekChatModel 在检测到 function call 时手动执行
"""
from __future__ import annotations

import json
from typing import Any, Callable

from langchain_core.tools import StructuredTool, tool

from app.tools import telecom_tools


# -------- 工具声明（LangChain 风格）【V】 --------

@tool
def query_balance(phone_no: str) -> str:
    """查询指定手机号的账户余额（元）。参数 phone_no 必填。"""
    return json.dumps(telecom_tools.query_balance(phone_no=phone_no), ensure_ascii=False)


@tool
def query_data_usage(phone_no: str) -> str:
    """查询指定手机号本月流量使用情况（MB）。参数 phone_no 必填。"""
    return json.dumps(telecom_tools.query_data_usage(phone_no=phone_no), ensure_ascii=False)


@tool
def open_roaming(phone_no: str, country: str) -> str:
    """为指定手机号开通某国家/地区的国际漫游业务。需要 phone_no 和 country。"""
    return json.dumps(telecom_tools.open_roaming(phone_no=phone_no, country=country), ensure_ascii=False)


@tool
def change_package(phone_no: str, package_id: str) -> str:
    """变更指定手机号的资费套餐。需要 phone_no 与新套餐 ID package_id。"""
    return json.dumps(telecom_tools.change_package(phone_no=phone_no, package_id=package_id), ensure_ascii=False)


@tool
def submit_complaint_ticket(phone_no: str, content: str) -> str:
    """为指定手机号提交一条投诉工单。需要 phone_no 和投诉内容 content。"""
    return json.dumps(telecom_tools.submit_complaint_ticket(phone_no=phone_no, content=content), ensure_ascii=False)


# -------- 公开 API --------

ALL_TOOLS: list[StructuredTool] = [
    query_balance,
    query_data_usage,
    open_roaming,
    change_package,
    submit_complaint_ticket,
]


def build_tool_func_map(tools: list[StructuredTool] | None = None) -> dict[str, Callable[..., Any]]:
    """tool_func_map: 函数名 -> 可直接调用的函数。【V】"""
    tools = tools or ALL_TOOLS
    out: dict[str, Callable[..., Any]] = {}
    for t in tools:
        # 直接绑定到底层业务函数（不经 LangChain）以便手动执行
        impl = getattr(telecom_tools, t.name, None)
        if impl is None:
            # 兜底：用 LangChain 工具自身
            out[t.name] = t.invoke  # type: ignore[assignment]
        else:
            out[t.name] = impl
    return out
