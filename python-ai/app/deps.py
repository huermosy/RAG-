"""极简依赖注入容器：组装一次，全局复用。"""
from __future__ import annotations

from functools import lru_cache

from app.agent.flow_agent import FlowAgent
from app.config import get_settings
from app.llm.deepseek_client import DeepSeekClient
from app.llm.mock_deepseek import MockDeepSeekClient
from app.rag.embedder import BgeEmbedder
from app.rag.faq_chain import FaqChain
from app.rag.vector_store import MilvusFaqStore
from app.router.hybrid_router import HybridRouter


@lru_cache(maxsize=1)
def deepseek_client():
    """根据 LLM_MODE 决定走真实 DeepSeek 还是 mock。

    返回类型对外都满足"chat_completion / chat_text"鸭子接口。
    """
    mode = (get_settings().llm_mode or "real").lower()
    if mode == "mock":
        return MockDeepSeekClient()
    return DeepSeekClient()


@lru_cache(maxsize=1)
def embedder() -> BgeEmbedder:
    return BgeEmbedder()


@lru_cache(maxsize=1)
def vector_store() -> MilvusFaqStore:
    return MilvusFaqStore()


@lru_cache(maxsize=1)
def router() -> HybridRouter:
    return HybridRouter(deepseek_client())


@lru_cache(maxsize=1)
def faq_chain() -> FaqChain:
    return FaqChain(embedder(), vector_store(), deepseek_client())


@lru_cache(maxsize=1)
def flow_agent() -> FlowAgent:
    return FlowAgent(deepseek_client())
