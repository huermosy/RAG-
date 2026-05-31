# 需求文档（Requirements Specification）

> 项目：电信 CRM 智能客服 POC（Telecom CRM Smart Service POC）
> 版本：v0.1（POC）
> 输入依据：`BV1ETvTzsEgP-poc-rebuild-spec.md`（视频字幕整理稿）
> 标注规范：
> - **【V】** 视频明确提到
> - **【D】** 视频未说明，为让 POC 可运行而做的默认决策

---

## 1. 项目背景

【V】 这是一个面向电信业务 CRM 场景的智能客服验证性原型（POC），用于验证大模型在以下方面的可行性：

- 智能问答
- 自动工单流转
- 意图识别与路由

整体采用 **Java + Python 解耦架构**，目标是辅助后续产品研发，而非生产级系统。

## 2. 角色与场景

| 角色 | 场景 |
|---|---|
| 终端客户 | 在前端对话框输入业务问题（如"我套餐里还剩多少流量"、"帮我开通漫游"）|
| 后端客服系统 | 接管用户输入，调度智能子服务，统一返回结果 |
| 智能子服务 | 判断意图、检索知识库、执行业务工单 |

## 3. 功能需求（FR）

### FR-1 用户问答入口【V】
- Java 网关接收用户原始问题
- 通过 HTTP POST JSON 转发给 Python 子服务
- Python 子服务返回统一 JSON，Java 再返回给前端

### FR-2 意图路由【V】
- Python 入口先经过 `hybrid router`
- 用大模型判断意图，输出限定在：
  - `FAQ` —— 问答类
  - `flow` —— 工单类
  - `unknown` —— 无法判断
- 路由 Prompt 规则：
  - "问问题" → `FAQ`
  - "让系统做事" → `flow`
  - 否则 → `unknown`
- 稳定性约束【V】：温度=0；输出 `strip().lower()`；只认 `FAQ`/`flow`，其余按 `unknown` 处理

### FR-3 FAQ 问答链（手写 RAG）【V】
- 不使用 LangChain retriever / chain / memory
- 准备模拟 FAQ JSON 数据【V】
- 用 **sentence-transformers + 本地 BGE 中文模型**，输出 **512 维向量**【V】
- 用 **Milvus** 存储和检索【V】
- 查询流程：用户问题向量化 → Milvus 相似度检索 → 取 top-K → 拼 Prompt → DeepSeek Chat → 返回答案

### FR-4 工具执行链（Agent + Function Call）【V】
- 使用 LangChain 的 agent / tool 框架，**模型层用作者自封装的 DeepSeek Chat Model**
- 本地工具用 `@tool` 装饰器注册，并维护 `tool_func_map`【V】
- 实现"LangChain Tool → DeepSeek JSON Schema"的转换器【V】
- 自定义 `BaseChatModel` 子类，重写 `_generate`（字幕识别不稳，原意是 `generate` 或底层 `_call`）【V】
- 手动解析 function call 结果，从 `tool_func_map` 找函数执行，封装成 `AIMessage` 回流【V】
- Agent 类型使用 `OPENAI_FUNCTIONS`【V】

### FR-5 Java 与 Python 交互【V】
- Java 侧：**WebClient**（非阻塞、响应式、面向流式扩展）
- Python 侧：**FastAPI**
- 传输：HTTP + JSON

### FR-6 前端【D】
- 提供一个极简 HTML 单页聊天界面（原生 JS、无构建工具）
- 后端用 **SSE** 流式返回回答内容（贴合视频中"WebClient 未来可扩展流式"的描述）

## 4. 非功能需求（NFR）

| 编号 | 描述 | 来源 |
|---|---|---|
| NFR-1 | 解耦：Java 与 Python 通过 HTTP 协议解耦，互不依赖对方运行时 | 【V】|
| NFR-2 | Java 调用非阻塞，避免 LLM 长延迟导致线程占用 | 【V】|
| NFR-3 | Milvus 配置：512 维 / IVF 索引 / L2 距离 | 【V】|
| NFR-4 | 模型温度 = 0 用于路由稳定性 | 【V】|
| NFR-5 | docker-compose 一键起依赖（Milvus + etcd + minio）| 【D】|
| NFR-6 | 提供启动脚本与 README，新机器 30 分钟内能跑起来 | 【D】|

## 5. 数据需求

### 5.1 FAQ 示例数据（电信 CRM 主题）【D】
- 位置：`python-ai/data/faq.json`
- 结构：`[{"id": int, "question": str, "answer": str, "category": str}]`
- 示例条数：约 20 条

### 5.2 Flow 工具清单【D，主题贴合视频示例】
1. `query_balance(phone_no)` —— 查询余额
2. `query_data_usage(phone_no)` —— 查询流量
3. `open_roaming(phone_no, country)` —— 开通漫游
4. `change_package(phone_no, package_id)` —— 变更套餐
5. `submit_complaint_ticket(phone_no, content)` —— 提交投诉工单

## 6. 接口契约

### 6.1 Java → Python：`POST /ai/chat`
```json
// Request
{ "session_id": "string", "question": "string" }

// Response
{
  "route": "FAQ|flow|unknown",
  "answer": "string",
  "evidence": [ {"id": 1, "question": "...", "score": 0.123} ],
  "tool_calls": [ {"name": "open_roaming", "args": {...}, "result": "..."} ]
}
```

### 6.2 用户 → Java：`POST /api/chat`（同 6.1 字段，Java 透传）
### 6.3 用户 → Java：`GET /api/chat/stream?session_id=&question=`（SSE 流式）【D】

## 7. 验收标准（AC）

| 编号 | 标准 |
|---|---|
| AC-1 | `docker compose up -d` 起 Milvus；运行一次 `scripts/build_index.py` 完成数据灌入 |
| AC-2 | 启动 Python 服务后 `curl POST /ai/chat {"question":"积分怎么查"}` 返回 `route=FAQ` 且有答案 |
| AC-3 | 启动 Python 服务后 `curl POST /ai/chat {"question":"帮我开通日本漫游"}` 返回 `route=flow` 且 `tool_calls[0].name=open_roaming` |
| AC-4 | 模糊输入返回 `route=unknown` 而不是抛错 |
| AC-5 | Java 服务启动后浏览器打开 `http://localhost:8080/` 可看到聊天页并能流式收到答案 |
| AC-6 | 单元测试覆盖：router 三分支、tool_func_map 命中、JSON Schema 转换器 |

## 8. 范围外（Out of Scope）

- 鉴权 / 多租户
- 日志聚合与监控告警
- 多轮对话记忆 / query rewrite / rerank（已在视频中作为"未来扩展"）
- 真实 CRM 后端对接（工具均为本地 mock 实现）
- 高可用 / Milvus 集群模式
