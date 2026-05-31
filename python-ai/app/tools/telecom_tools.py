"""【D】电信 CRM 工单类工具的 mock 实现。

特意做成纯函数，无外部依赖；未来对接真实 Java CRM 时只需替换实现。
"""
from __future__ import annotations

import random
from typing import Any


def query_balance(phone_no: str) -> dict[str, Any]:
    """查询账户余额（元）。"""
    return {"phone_no": phone_no, "balance_yuan": round(random.uniform(10, 200), 2)}


def query_data_usage(phone_no: str) -> dict[str, Any]:
    """查询当月流量使用情况（MB）。"""
    used = random.randint(500, 5000)
    return {"phone_no": phone_no, "used_mb": used, "remaining_mb": max(0, 10240 - used)}


def open_roaming(phone_no: str, country: str) -> dict[str, Any]:
    """开通漫游业务。"""
    return {
        "phone_no": phone_no,
        "country": country,
        "status": "已提交开通申请",
        "expected_active_minutes": 10,
    }


def change_package(phone_no: str, package_id: str) -> dict[str, Any]:
    """变更套餐。"""
    return {
        "phone_no": phone_no,
        "new_package_id": package_id,
        "status": "已提交套餐变更工单",
    }


def submit_complaint_ticket(phone_no: str, content: str) -> dict[str, Any]:
    """提交投诉工单。"""
    ticket_no = f"T{random.randint(100000, 999999)}"
    return {
        "phone_no": phone_no,
        "ticket_no": ticket_no,
        "content": content[:200],
        "status": "已受理",
    }
