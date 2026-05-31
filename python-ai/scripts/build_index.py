"""一键构建 FAQ 向量索引：读取 data/faq.json -> 向量化 -> 写入 Milvus。"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

# 让脚本可以在 python-ai/ 下直接 `python scripts/build_index.py`
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.rag.embedder import BgeEmbedder  # noqa: E402
from app.rag.vector_store import MilvusFaqStore  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("build_index")


def main() -> None:
    s = get_settings()
    faq_path = ROOT / s.faq_data_path
    if not faq_path.exists():
        raise SystemExit(f"FAQ 数据文件不存在: {faq_path}")

    items = json.loads(faq_path.read_text(encoding="utf-8"))
    log.info("加载 FAQ 条数: %s", len(items))

    embedder = BgeEmbedder()
    questions = [item["question"] for item in items]
    answers = [item["answer"] for item in items]
    ids = [int(item["id"]) for item in items]

    log.info("开始向量化...")
    embeddings = embedder.embed(questions)
    log.info("向量化完成，维度: %s", len(embeddings[0]) if embeddings else 0)

    store = MilvusFaqStore()
    store.ensure_collection(drop_existing=True)
    n = store.insert(ids=ids, embeddings=embeddings, questions=questions, answers=answers)
    log.info("已写入 Milvus: %s 条", n)
    log.info("集合 num_entities = %s", store.count())


if __name__ == "__main__":
    main()
