"""文本向量化封装 —— 视频明确：sentence-transformers + 本地 BGE 中文 + 512 维【V】。

解耦：对外只暴露 embed(list[str]) -> list[list[float]]，不暴露任何模型对象。
"""
from __future__ import annotations

import logging
from typing import Sequence

from app.config import get_settings

logger = logging.getLogger(__name__)


class BgeEmbedder:
    """对 sentence_transformers.SentenceTransformer 的极薄封装。"""

    def __init__(self, model_path: str | None = None, expected_dim: int | None = None) -> None:
        s = get_settings()
        self.model_path = model_path or s.bge_model_path
        self.expected_dim = expected_dim or s.embedding_dim
        self._model = None  # 延迟加载，避免 import 期触发下载

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        # 延迟 import，方便测试时打桩
        from sentence_transformers import SentenceTransformer

        logger.info("加载 BGE 中文向量模型: %s", self.model_path)
        self._model = SentenceTransformer(self.model_path)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        self._ensure_loaded()
        # 关闭 normalize：视频明确未归一化、配合 Milvus L2【V】
        vecs = self._model.encode(  # type: ignore[union-attr]
            list(texts),
            normalize_embeddings=False,
            convert_to_numpy=True,
        )
        out = vecs.tolist()
        if out and len(out[0]) != self.expected_dim:
            # 仅警告：使用者已设置正确模型时维度匹配；模型不同请改 BGE_MODEL_PATH/embedding_dim
            logger.warning(
                "向量维度 %s 与期望 %s 不符，请确认 BGE_MODEL_PATH 与 embedding_dim 配置一致。",
                len(out[0]),
                self.expected_dim,
            )
        return out
