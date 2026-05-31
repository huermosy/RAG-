"""集中式配置，便于解耦：所有模块只读这里，不读 os.environ。"""
from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # DeepSeek（视频原项目使用 DeepSeek Chat API + function call）
    deepseek_api_key: str = Field(default="", alias="DEEPSEEK_API_KEY")
    deepseek_base_url: str = Field(default="https://api.deepseek.com", alias="DEEPSEEK_BASE_URL")
    deepseek_model: str = Field(default="deepseek-chat", alias="DEEPSEEK_MODEL")
    deepseek_timeout_seconds: float = Field(default=30.0)

    # LLM_MODE=real|mock。mock 模式下不调真实 DeepSeek，便于无 Key 演示
    llm_mode: str = Field(default="real", alias="LLM_MODE")

    # 向量模型 —— 视频明确：本地 BGE 中文，512 维
    bge_model_path: str = Field(default="BAAI/bge-small-zh-v1.5", alias="BGE_MODEL_PATH")
    embedding_dim: int = Field(default=512)

    # Milvus —— 视频明确：IVF / L2 / 512
    milvus_host: str = Field(default="localhost", alias="MILVUS_HOST")
    milvus_port: str = Field(default="19530", alias="MILVUS_PORT")
    milvus_collection: str = Field(default="faq_collection")
    milvus_index_type: str = Field(default="IVF_FLAT")
    milvus_metric_type: str = Field(default="L2")
    milvus_nlist: int = Field(default=128)

    # FAQ 数据
    faq_data_path: str = Field(default="data/faq.json")
    rag_top_k: int = Field(default=3)


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
