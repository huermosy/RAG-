"""Milvus 封装 —— 视频明确：IVF / L2 / 512 维【V】。

解耦：对外只暴露 (ensure_collection / insert / search / count)，
不暴露 pymilvus 类型。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Sequence

from app.config import get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SearchHit:
    id: int
    question: str
    answer: str
    score: float


class MilvusFaqStore:
    """FAQ 数据 + 向量的 Milvus 存储。"""

    _FIELD_ID = "id"
    _FIELD_VEC = "embedding"
    _FIELD_Q = "question"
    _FIELD_A = "answer"

    def __init__(self) -> None:
        self._s = get_settings()
        self._connected = False

    # -------- 连接 --------

    def connect(self) -> None:
        if self._connected:
            return
        from pymilvus import connections

        connections.connect(
            alias="default", host=self._s.milvus_host, port=self._s.milvus_port
        )
        self._connected = True
        logger.info("Milvus 已连接 %s:%s", self._s.milvus_host, self._s.milvus_port)

    # -------- DDL --------

    def ensure_collection(self, drop_existing: bool = False):
        from pymilvus import (
            Collection,
            CollectionSchema,
            DataType,
            FieldSchema,
            utility,
        )

        self.connect()
        name = self._s.milvus_collection

        if utility.has_collection(name):
            if drop_existing:
                logger.info("删除已存在的 collection: %s", name)
                utility.drop_collection(name)
            else:
                col = Collection(name)
                col.load()
                return col

        fields = [
            FieldSchema(name=self._FIELD_ID, dtype=DataType.INT64, is_primary=True, auto_id=False),
            FieldSchema(name=self._FIELD_VEC, dtype=DataType.FLOAT_VECTOR, dim=self._s.embedding_dim),
            FieldSchema(name=self._FIELD_Q, dtype=DataType.VARCHAR, max_length=512),
            FieldSchema(name=self._FIELD_A, dtype=DataType.VARCHAR, max_length=2048),
        ]
        schema = CollectionSchema(fields, description="电信 CRM POC FAQ 向量库")
        col = Collection(name, schema=schema)

        # 视频明确：IVF + L2【V】
        col.create_index(
            field_name=self._FIELD_VEC,
            index_params={
                "index_type": self._s.milvus_index_type,
                "metric_type": self._s.milvus_metric_type,
                "params": {"nlist": self._s.milvus_nlist},
            },
        )
        col.load()
        logger.info("创建并加载 collection: %s", name)
        return col

    # -------- 写 --------

    def insert(
        self,
        ids: Sequence[int],
        embeddings: Sequence[Sequence[float]],
        questions: Sequence[str],
        answers: Sequence[str],
    ) -> int:
        from pymilvus import Collection

        col: Collection = self.ensure_collection()
        col.insert(
            [
                list(ids),
                [list(e) for e in embeddings],
                list(questions),
                list(answers),
            ]
        )
        col.flush()
        return len(ids)

    # -------- 读 --------

    def search(self, embedding: Sequence[float], top_k: int = 3) -> list[SearchHit]:
        from pymilvus import Collection

        col: Collection = self.ensure_collection()
        results = col.search(
            data=[list(embedding)],
            anns_field=self._FIELD_VEC,
            param={"metric_type": self._s.milvus_metric_type, "params": {"nprobe": 10}},
            limit=top_k,
            output_fields=[self._FIELD_Q, self._FIELD_A],
        )
        hits = []
        for h in results[0]:
            hits.append(
                SearchHit(
                    id=int(h.id),
                    question=h.entity.get(self._FIELD_Q),
                    answer=h.entity.get(self._FIELD_A),
                    score=float(h.distance),
                )
            )
        return hits

    def count(self) -> int:
        from pymilvus import Collection

        col: Collection = self.ensure_collection()
        return int(col.num_entities)
