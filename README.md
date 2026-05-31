# 电信 CRM 智能客服 POC（Java + Python 解耦）

> 基于 B 站视频 [BV1ETvTzsEgP](https://www.bilibili.com/video/BV1ETvTzsEgP/) 字幕整理稿复刻的可运行 POC。
> 完整文档：[需求](docs/requirements.md) · [概要设计](docs/design.md) · [复刻 Spec](BV1ETvTzsEgP-poc-rebuild-spec.md)

## ✨ 特性

- **Java + Python 解耦架构**：Java（Spring Boot 3 + WebFlux）做业务网关，Python（FastAPI）做智能逻辑
- **意图路由**：DeepSeek 大模型判断 `FAQ / flow / unknown`，温度=0
- **手写 RAG**：sentence-transformers + 本地 BGE 中文向量（512 维） + Milvus（IVF / L2）
- **Function Call**：自定义 `BaseChatModel` 包装 DeepSeek + LangChain Agent + 本地工具表
- **SSE 流式聊天页**：原生 JS，无构建依赖

## 🏗️ 项目结构

```
RAG_first/
├── docs/                       # 需求文档 + 概要设计
├── java-gateway/               # Spring Boot 3 + WebFlux 网关
├── python-ai/                  # FastAPI 智能子服务
│   ├── app/
│   │   ├── llm/                # DeepSeek 客户端 + LangChain 包装器
│   │   ├── router/             # hybrid router 意图判断
│   │   ├── rag/                # 向量模型 + Milvus + 手写 RAG 链
│   │   ├── agent/              # Agent + 工具 schema 转换
│   │   ├── tools/              # 本地工具实现 + registry
│   │   └── schemas/            # Pydantic DTO
│   ├── data/faq.json           # FAQ 知识库示例数据
│   └── scripts/build_index.py  # 一键构建向量索引
├── deploy/docker-compose.yml   # Milvus + etcd + minio
└── BV1ETvTzsEgP-poc-rebuild-spec.md   # 视频字幕整理稿
```

## 🚀 快速启动

### 0. 前置要求

- Docker / Docker Desktop
- Python 3.10+
- JDK 17+，Maven 3.8+
- DeepSeek API Key（[申请入口](https://platform.deepseek.com/)）

### 1. 启动 Milvus

```bash
cd deploy
docker compose up -d
# 等约 30s，检查 milvus 健康
docker compose ps
```

### 2. 启动 Python AI 服务

```bash
cd python-ai
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

pip install -r requirements.txt

# 设置 DeepSeek Key
# Windows:
set DEEPSEEK_API_KEY=sk-xxx
# Linux/Mac:
export DEEPSEEK_API_KEY=sk-xxx

# 首次执行：下载 BGE 模型 + 构建 FAQ 向量索引
python scripts/build_index.py

# 启动服务
uvicorn app.main:app --reload --port 9000
```

### 3. 启动 Java 网关

```bash
cd java-gateway
mvn spring-boot:run
```

### 4. 体验

打开 [http://localhost:8080/](http://localhost:8080/) 进入聊天页。或用 curl：

```bash
# FAQ 走 RAG
curl -X POST http://localhost:8080/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"session_id":"s1","question":"我的积分怎么查询"}'

# Flow 走工具调用
curl -X POST http://localhost:8080/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"session_id":"s1","question":"帮我开通日本漫游，号码 13800001111"}'
```

## 🧪 运行测试

```bash
# Python
cd python-ai && pytest -q

# Java
cd java-gateway && mvn test
```

## 🔑 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `DEEPSEEK_API_KEY` | （必填）| DeepSeek 接口 Key |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | 可替换为兼容代理 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 模型名 |
| `MILVUS_HOST` | `localhost` | Milvus 主机 |
| `MILVUS_PORT` | `19530` | Milvus 端口 |
| `BGE_MODEL_PATH` | `BAAI/bge-small-zh-v1.5` | 512 维中文向量模型 |
| `AI_BASE_URL` (Java) | `http://localhost:9000` | Python 服务地址 |

## 🧩 主流程

```
用户 → Java /api/chat → WebClient → Python /ai/chat
                                      ↓
                                  HybridRouter（大模型判断）
                                      ↓
                       ┌──────────────┼──────────────┐
                       ↓              ↓              ↓
                    FAQ            flow            unknown
                  (手写RAG)    (LangChain Agent)   兜底
```

## ⚖️ 与视频原项目的偏差

详见 `docs/design.md` §10。所有"视频未明确、本项目补充"的实现点在源码注释和文档中均以 `【D】` 标注。

## 📝 License

MIT
