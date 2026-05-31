"""统一的对外 DTO。Java 端 DTO 与此一一对应。"""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Route(str, Enum):
    FAQ = "FAQ"
    FLOW = "flow"
    UNKNOWN = "unknown"


class ChatRequest(BaseModel):
    session_id: str = Field(default="default")
    question: str


class Evidence(BaseModel):
    id: int
    question: str
    score: float


class ToolCall(BaseModel):
    name: str
    args: dict[str, Any]
    result: str


class ChatResponse(BaseModel):
    route: Route
    answer: str
    evidence: list[Evidence] = Field(default_factory=list)
    tool_calls: list[ToolCall] = Field(default_factory=list)
