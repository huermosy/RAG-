# 概要设计文档（High-Level Design）

> 配套阅读：`docs/requirements.md`、`BV1ETvTzsEgP-poc-rebuild-spec.md`
> 标注规范同需求文档：【V】= 视频明确；【D】= POC 默认补全

---

## 1. 架构总览

```
+----------------+         HTTP POST JSON          +-------------------+
|                |  ───────────────────────────►  |                   |
|  Java Gateway  |                                 |  Python AI Svc    |
|  Spring Boot 3 |  ◄───────────────────────────  |  FastAPI          |
|  + WebFlux     |        统一 JSON 响应           |                   |
|  (WebClient)   |                                 |                   |
+--------+-------+                                 +---------+---------+
         │                                                   │
         │ SSE                                               │ pymilvus
         ▼                                                   ▼
  Browser (chat.html)                                    +---------+
                                                          | Milvus  |
                                                          | + etcd  |
                                                          | + minio |
                                                          +---------+
                                                          ▲
                                                          │
                                  +-----------------------+----------+
                                  │                                  │
                          sentence-transformers              DeepSeek Chat API
                          (本地 BGE 中文 512 维)              (HTTPS)
```

【V】 Java 主框架 + Python 智能逻辑，HTTP 解耦。

## 2. 子系统职责切分

### 2.1 Java Gateway（`java-gateway/`）
- 暴露用户面 API：`POST /api/chat`、`GET /api/chat/stream`（SSE）
- 转发请求至 Python：`AiServiceClient`（基于 WebClient）
- **不感知** RAG / Agent / 向量库等智能细节
- 仅做协议适配、超时控制、错误兜底

### 2.2 Python AI Service（`python-ai/`）
- 暴露内部 API：`POST /ai/chat`
- 入口 → `HybridRouter`（意图判断）→ 分发到：
  - `FaqChain`（手写 RAG）
  - `FlowAgent`（LangChain Agent + 自定义 DeepSeek）
- 对外只返回统一 `ChatResponse`

### 2.3 数据/模型依赖
- Milvus standalone（docker-compose）
- HuggingFace BGE 中文向量模型（首次运行下载）
- DeepSeek 官方 Chat API（需 API Key）

## 3. Python 端模块设计（解耦关键）

```
python-ai/app/
├── main.py                # FastAPI 入口
├── deps.py                # 依赖注入容器（router / faq / agent / llm / vector_store）
├── schemas/
│   └── chat.py            # ChatRequest / ChatResponse / Route 枚举
├── llm/
│   ├── deepseek_client.py # 纯 HTTP 客户端，无 LangChain 依赖
│   └── deepseek_chat_model.py  # 继承 BaseChatModel 的 LangChain 包装【V】
├── router/
│   └── hybrid_router.py   # 路由 Prompt + 输出归一化【V】
├── rag/
│   ├── embedder.py        # 封装 sentence-transformers / BGE【V】
│   ├── vector_store.py    # 封装 pymilvus（IVF / L2 / 512）【V】
│   └── faq_chain.py       # 手写 RAG：检索 → 拼 Prompt → DeepSeek【V】
├── agent/
│   ├── tool_schema.py     # LangChain Tool ↔ DeepSeek JSON Schema 转换【V】
│   └── flow_agent.py      # initialize_agent + OPENAI_FUNCTIONS【V】
└── tools/
    ├── registry.py        # tool_func_map（函数名 → 实际函数）【V】
    └── telecom_tools.py   # 5 个本地 mock 工具【D】
```

### 3.1 解耦原则
1. **LLM 协议层** 与 **LangChain 适配层** 分离：`deepseek_client.py` 不含任何 LangChain import，可单独测试。
2. **向量库** 与 **业务链** 分离：`vector_store.py` 暴露 `insert(texts, embeddings, metas)` / `search(embedding, top_k)` 通用接口，`faq_chain.py` 不直接 import pymilvus。
3. **工具注册** 与 **工具实现** 分离：`telecom_tools.py` 只关心业务逻辑；`registry.py` 维护映射；`tool_schema.py` 负责协议转换。三者间用纯函数耦合。
4. **路由策略** 与 **下游链** 分离：`HybridRouter` 只输出枚举值，不负责执行；`main.py` 根据枚举值 dispatch。

### 3.2 关键时序

#### 3.2.1 FAQ 路径
```
Client → main.py:/ai/chat → HybridRouter.classify(q)
   → FaqChain.answer(q):
       embedder.embed([q]) → vector_store.search(...) → 拼 Prompt → DeepSeekClient.chat_completion(...)
   → ChatResponse
```

#### 3.2.2 Flow 路径
```
Client → main.py:/ai/chat → HybridRouter.classify(q) → FlowAgent.run(q)
   FlowAgent 内部：
     agent.invoke(q) → DeepSeekChatModel._generate(messages)
       → DeepSeekClient.chat_completion(messages, tools=tool_schema.to_deepseek_schema(tools))
       → 若 function_call: 用 registry.lookup(name) 执行 → AIMessage(tool_result)
       → 再交回 agent 继续推理 / 终止
   → ChatResponse
```

## 4. Java 端模块设计

```
java-gateway/src/main/java/com/example/crmchat/
├── CrmChatApplication.java
├── controller/ChatController.java   # POST /api/chat ; GET /api/chat/stream (SSE)
├── client/AiServiceClient.java      # WebClient 调 Python
├── dto/                             # ChatRequest / ChatResponse / Evidence / ToolCall
└── config/WebClientConfig.java      # WebClient Bean + 超时配置
```

### 4.1 解耦原则
1. **Controller** 不知道 WebClient，依赖 `AiServiceClient` 接口（便于 mock）
2. **DTO** 与 Python `schemas` 字段一一对应，但 Java 侧用 record + Jackson 注解，独立演进
3. **配置** 集中在 `application.yml`，无硬编码地址

## 5. 关键设计决策

| 决策 | 选项 | 理由 |
|---|---|---|
| 路由策略 | 大模型判断（非关键词）| 【V】视频原意 |
| 温度 | 0 | 【V】 |
| 向量模型 | BGE 中文 512 维 | 【V】 |
| 索引类型 | IVF_FLAT | 【V】"IVF"; FLAT 是 IVF 族最常见、对小规模数据足够 |
| 距离度量 | L2 | 【V】 |
| Agent 类型 | OPENAI_FUNCTIONS | 【V】 |
| Java 框架 | Spring Boot 3 + WebFlux | 【V】 WebClient 非阻塞 |
| 前端 | 单页 HTML + SSE | 【D】最小验证 + 贴合"未来流式扩展" |
| FAQ top_k | 3 | 【D】POC 经验值 |
| Milvus 部署 | standalone docker-compose | 【D】 |

## 6. 接口与数据契约

详见需求文档 §6。Python 内部 `Route` 枚举：

```python
class Route(str, Enum):
    FAQ = "FAQ"
    FLOW = "flow"
    UNKNOWN = "unknown"
```

## 7. 错误处理策略【D】

| 场景 | 处理 |
|---|---|
| DeepSeek 超时/失败 | 捕获 → 返回 `unknown` 路由 + 兜底文案 |
| Milvus 不可达 | 启动失败 fail-fast；运行时降级为返回 `evidence=[]` 的兜底 |
| 工具执行抛错 | 捕获 → `tool_calls[i].result = "执行失败: ..."` |
| Java 端 Python 不可达 | 返回 502 + 友好错误 JSON |

## 8. 测试策略【D】

- **Python 单测**：router 三分支、tool_schema 转换、registry 命中、embedder shape、vector_store mock-search、faq_chain 端到端（mock LLM）
- **Java 单测**：Controller + WebClient mock（用 MockWebServer）

## 9. 部署拓扑【D】

```
开发/POC 环境：
- docker-compose：milvus + etcd + minio
- 宿主机：python uvicorn :9000, java :8080
- DeepSeek：公网 HTTPS
```

## 10. 与视频偏差声明

| 项 | 视频 | 本实现 |
|---|---|---|
| `_generate` vs `_call` | 字幕不清晰 | 采用 `_generate`（LangChain BaseChatModel 推荐重写点）|
| IVF 子类型 | 仅说 IVF | 采用 `IVF_FLAT`（最稳，POC 数据量小）|
| Prompt 文本 | 仅给规则 | 自行写最小可用文本，标注【D】 |
| 工具清单 | 仅举例 `开通漫游` | 自行扩展为 5 个电信工具 |
| 前端 | 未说明 | 自行加 SSE 单页 |
