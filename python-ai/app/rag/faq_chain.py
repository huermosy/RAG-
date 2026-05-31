"""手写 RAG 链 —— 视频强调【V】：不使用 LangChain retriever/chain/memory。

流程：
  1. 用户问题向量化
  2. Milvus 相似度检索 top-K
  3. 把检索到的 (question, answer) 拼进 Prompt 作为上下文
  4. 调 DeepSeek Chat 生成答案
"""
from __future__ import annotations

import logging

from app.config import get_settings
from app.llm.deepseek_client import DeepSeekClient, DeepSeekError
from app.rag.embedder import BgeEmbedder
from app.rag.vector_store import MilvusFaqStore, SearchHit
from app.schemas.chat import Evidence

logger = logging.getLogger(__name__)

# 【D】 视频未给出 Prompt 文本，按其描述自行最小化撰写
_RAG_SYSTEM_PROMPT = """你是电信 CRM 智能客服。请严格根据下面给出的"参考资料"用中文回答用户问题。
要求：
- 优先复述参考资料中的事实
- 若参考资料无法回答，直接说"暂时无法在知识库中找到相关信息，建议咨询人工客服"
- 不要编造资费或政策细节
- 用简洁的列表或一两句话回答"""

_RAG_USER_TEMPLATE = """参考资料：
{context}

用户问题：{question}"""


class FaqChain:
    def __init__(
        self,
        embedder: BgeEmbedder,
        store: MilvusFaqStore,
        llm: DeepSeekClient,
        top_k: int | None = None,
    ) -> None:
        self._embedder = embedder
        self._store = store
        self._llm = llm
        self._top_k = top_k or get_settings().rag_top_k

    def answer(self, question: str) -> tuple[str, list[Evidence]]:
        # 1. 向量化
        vec = self._embedder.embed([question])[0]

        # 2. 检索
        hits: list[SearchHit] = self._store.search(vec, top_k=self._top_k)
        if not hits:
            return ("暂时无法在知识库中找到相关信息，建议咨询人工客服。", [])

        # 3. 拼 Prompt
        context = "\n\n".join(
            f"[{i+1}] 问题：{h.question}\n答案：{h.answer}" for i, h in enumerate(hits)
        )
        user_msg = _RAG_USER_TEMPLATE.format(context=context, question=question)

        # 4. 生成
        try:
            answer = self._llm.chat_text(
                [
                    {"role": "system", "content": _RAG_SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
                temperature=0.0,
            )
        except DeepSeekError as e:
            logger.warning("DeepSeek 生成失败，降级直接返回最近 FAQ: %s", e)
            answer = hits[0].answer

        evidence = [Evidence(id=h.id, question=h.question, score=h.score) for h in hits]
        return answer, evidence
