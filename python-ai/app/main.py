"""FastAPI 入口 —— Python AI 子服务对外暴露 /ai/chat。"""
from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException

from app.deps import faq_chain, flow_agent, router
from app.schemas.chat import ChatRequest, ChatResponse, Route

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Telecom CRM Smart Service - AI", version="0.1.0")


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ai/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    question = (req.question or "").strip()
    if not question:
        raise HTTPException(status_code=400, detail="question 不能为空")

    route = router().classify(question)
    logger.info("session=%s question=%s route=%s", req.session_id, question, route.value)

    if route == Route.FAQ:
        answer, evidence = faq_chain().answer(question)
        return ChatResponse(route=route, answer=answer, evidence=evidence)

    if route == Route.FLOW:
        answer, tool_calls = flow_agent().run(question)
        return ChatResponse(route=route, answer=answer, tool_calls=tool_calls)

    return ChatResponse(
        route=Route.UNKNOWN,
        answer="抱歉，未能理解您的问题。可以换一种说法试试，或描述您希望系统做什么。",
    )
