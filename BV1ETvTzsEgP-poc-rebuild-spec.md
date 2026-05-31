# 项目复刻说明（AI 可直接理解版）

以下内容仅基于视频字幕整理，用于让 AI 复刻一个“可运行的 POC”。  
原则：

- 不补充视频中未明确提到的实现细节
- 对明显的字幕识别错误做保守归一
- 对不确定处明确标注“未说明”或“待自行决定”

## 术语归一

根据字幕上下文，高置信度归一如下：

- `deep sick / deep sc / deep six / deep sk` -> `DeepSeek`
- `lane chain / land chain / line chain / lanchin / lanchen` -> `LangChain`
- `movers / mivers / nevers / universe / mas / mers` -> `Milvus`
- `BG1 / BG中文模型` -> `BGE 中文向量模型`
- `fast API` -> `FastAPI`
- `web client` -> `Java WebClient`
- `tour / tor` -> `tool`
- `JASON` -> `JSON`
- `方生扣 / function扣 / tour cos` -> `function call`
- `RH` -> `RAG`

如果 AI 认为某个术语仍有歧义，优先保留“概念一致”而不是强行追求具体库名完全一致。

## 1. 项目目标

这是一个面向**电信业务 CRM 场景**的**智能客服验证性原型（POC）**。

目标是验证大模型在以下场景中的可行性：

- 智能问答
- 自动工单流转
- 意图识别与路由

系统结合了企业知识库，整体采用 **Java + Python 解耦架构**，用于辅助后续产品研发。

## 2. 系统总体架构

系统整体是 **Java + Python 混合架构**：

- `Java`：负责整个业务系统的主框架
- `Python`：负责所有智能相关逻辑

Java 会把用户输入的原始问题，通过 HTTP 请求（通常是 POST JSON）转发给 Python 子服务。  
Python 子服务负责：

- 判断问题属于什么类型
- 决定如何回答或执行
- 返回统一格式的 JSON 结果给 Java

Java 再把结果展示给前端用户。

## 3. 请求主流程

完整数据流如下：

1. 用户在前端或客服对话中输入问题
2. Java 业务系统接收原始问题
3. Java 通过 HTTP POST JSON 调用 Python 子服务
4. Python 的 FastAPI 接口接收请求
5. 先进入 `hybrid router` 路由模块进行意图判断
6. 根据判断结果走不同链路：
   - FAQ 问答链
   - 工单/动作执行链
7. Python 返回统一 JSON 响应
8. Java 接收结果并返回给前端

## 4. 意图识别与路由逻辑

Python 服务入口是一个 `FastAPI` 接口。  
请求进入后，会先经过一个叫 `hybrid router` 的路由模块。

这个模块负责判断用户问题属于哪种类型：

- `FAQ`：问答类  
  例如：`积分怎么查`
- `flow`：需要执行动作的工单类  
  例如：`帮我开通漫游`
- `unknown`：模型看不懂或无法判断

作者没有使用传统关键词匹配或单纯分类模型，而是直接使用大模型做判断。

### 4.1 路由 Prompt 逻辑

作者描述的 Prompt 规则大致如下：

- 如果用户是在“问问题”，返回 `FAQ`
- 如果用户是在“让系统做事”，返回 `flow`
- 如果无法判断，返回 `unknown`

做法是把用户原话拼进 Prompt，一起发给 `DeepSeek` 接口。

### 4.2 路由结果约束

为了提高稳定性，作者做了以下控制：

- 模型输出限制在三种结果里：`FAQ / flow / unknown`
- 接口温度设为 `0`
- 对模型输出先 `strip` 去空格
- 再 `lower` 统一小写
- 只认可 `FAQ` 和 `flow` 两类
- 其余情况按 `unknown` 处理

目标是让意图判断“既智能又靠谱”。

## 5. FAQ 问答链（RAG）

如果路由结果是问答类，则进入作者自己实现的 **RAG 问答链**。

### 5.1 设计原则

这部分**没有使用 LangChain 的 retriever / chain / memory 等高级封装**。  
作者强调：RAG 问答链是**完全手写**的。

### 5.2 数据准备

构建阶段，作者准备了一份**模拟 FAQ 问答 JSON 数据**，其中包含很多“问题-答案”对。

### 5.3 向量生成

- 使用 `sentence-transformers`
- 使用本地 `BGE 中文向量模型`
- 把每个 FAQ 问题转成 embedding 向量

字幕中提到该向量是 **512 维**

### 5.4 向量存储

作者使用 `Milvus` 存储向量，并通过其 SDK 写入向量库构建索引。

### 5.5 查询流程

查询阶段流程如下：

1. 用户问题进入系统
2. 用同样的本地 BGE 模型把用户问题转成向量
3. 使用 Milvus SDK 做相似度搜索
4. 取出最相关的若干条 FAQ 数据
5. 将检索结果拼进 Prompt 作为上下文
6. 再加上用户问题，发送给 `DeepSeek Chat API`
7. 返回最终回答

### 5.6 RAG 部分的特点

作者强调：

- embedding 如何生成，自己控制
- 向量如何存，自己控制
- 如何检索，自己控制
- Prompt 如何拼接，自己控制

因此即便不使用 LangChain 的 RAG 高级封装，也可以完成完整链路。

## 6. 工具执行链（Function Call / Agent）

如果路由结果是工单类，则进入基于 **LangChain Agent + DeepSeek function call** 的执行链。

### 6.1 设计原则

这部分使用了 LangChain 的：

- agent 概念
- tool 概念

但模型并不是直接使用官方 OpenAI 适配模型，而是作者自己封装的 `DeepSeek Chat Model`。

### 6.2 本地工具定义

作者定义了一组本地函数：

- 使用 `tool` 装饰器注册到工具列表
- 维护一个 `tool_func_map` 映射表，用于通过函数名查找实际执行函数

另外，作者还写了一个**工具定义转换器**：

- 将 LangChain 的工具对象
- 转成符合 DeepSeek 规范的 `JSON Schema`

目的是确保模型能够识别工具参数和结构。

### 6.3 自定义模型包装器

作者自定义了一个继承自 `LangChain BaseChatModel` 的模型类，用于包装 DeepSeek。

这个包装器的职责：

- 按 DeepSeek 接口格式打包请求
- 发送请求给 DeepSeek
- 识别返回结果里是否包含 function call
- 将结果转换回 LangChain 可接受的消息对象

字幕中明确提到：

- 重写了 `generate`
- 还重写了底层调用方法（字幕转写不稳定，可能是 `_call` 或同类方法）

核心思想是：  
**让原本不属于 LangChain 原生适配的大模型，变成 LangChain agent 可以接入和调度的标准模型接口。**

### 6.4 Agent 初始化

在让 agent 决定是否调用函数之前，作者会先完成初始化：

1. 生成一个带工具说明的 LLM 实例  
   即：包装后的 `DeepSeek Chat Model`
2. 将这个模型和工具列表一起传给 agent 初始化方法
3. 指定 agent 类型为 `OpenAI Functions`

这样 agent 才具备识别 function call 的能力。

### 6.5 工具调用流程

整体流程如下：

1. `agent.run` 接收用户输入
2. 输入进入作者封装好的 `DeepSeek Chat Model`
3. 在自定义 `generate` 中判断模型输出里是否触发 function call
4. 如果触发：
   - 从返回中拿到函数名和参数
   - 用函数名到本地 `tool_func_map` 里查找真实函数
   - 执行该函数
5. 执行结果再被手动封装成 LangChain 消息对象（如 `AIMessage`）
6. 再返回给 LangChain agent 执行链

### 6.6 为什么要手动执行函数

作者明确说明：

- 没有走 LangChain 默认的 function call 自动调度机制
- 因为封装的是自定义模型类
- 底层 `generate` 是自己写的

因此，**函数执行逻辑是作者自己接管的**。

如果换成 `ChatOpenAI` 这类 LangChain 官方已适配的模型：

- LangChain 会自动识别 function call
- 自动匹配工具
- 自动执行函数
- 整个过程可以自动闭环

作者选择手动接管，主要是为了：

- 兼容 `DeepSeek` 的定制接口
- 获得更强的调试能力
- 获得更强的控制权

## 7. Java 与 Python 的交互方式

作者提到 Java 和 Python 之间使用：

- Java 侧：`WebClient`
- Python 侧：`FastAPI`

### 7.1 选择 WebClient 的原因

作者给出的原因：

- `WebClient` 是非阻塞、响应式 HTTP 客户端
- 等待 LLM 返回内容时不会阻塞 Java 线程
- 可以提升性能和响应速度
- 适合调用高延迟、等待时间较长的 Python LLM 服务
- 对未来做流式处理更有扩展性

同时作者对比了阻塞式 HTTP 客户端，例如：

- `RestTemplate`

其问题是通常不支持细粒度流式处理，往往要等完整响应读完才返回。

## 8. 模型与向量方案

### 8.1 向量模型

作者用于文本向量化的是：

- 本地 `BGE 中文模型`
- 来源是 Hugging Face
- 用 `sentence-transformers` 调用

其特点：

- 中文表现较好
- 性能“比较轻量”
- 适合当前项目场景

### 8.2 为什么不用 DeepSeek embedding

作者说在其使用时：

- `DeepSeek` 还不支持 embedding 生成

因此改用本地 BGE 模型。

### 8.3 向量维度

字幕中明确提到：

- 输出向量维度是 `512`

### 8.4 为什么选 Milvus

作者对比了 `Elasticsearch` 和 `FAISS`：

- 没选 `Elasticsearch`：  
  因为其对高维向量支持较弱，检索性能和准确率不如专业向量数据库

- 没选 `FAISS`：  
  因为它是库而不是服务，缺少持久化和分布式支持，不太适合线上大规模多并发业务场景

因此使用了 `Milvus`。

### 8.5 Milvus 配置

作者提到主要配置了：

- 索引类型
- 距离度量方式
- 向量维度

其中：

- 向量维度：`512`
- 索引类型：`IVF`（倒排文件索引）
- 距离度量方式：`L2`

作者选择 `L2` 的原因：

- 向量是原始向量
- 没有做归一化
- 在这种情况下，L2 比内积或余弦更合适
- 对 FAQ 问答场景更可控

## 9. LangChain 在这个项目里的实际作用

作者对 LangChain 的定位比较克制。

### 9.1 用到的部分

主要用在：

- Agent 框架
- Tool 结构
- 工具 schema 注入
- 函数调用调度框架

### 9.2 没有用到的部分

RAG 部分没有使用：

- retriever
- chain
- memory

作者认为：

- LangChain 在向量检索部分过于黑盒
- 用本地 embedding 模型 + Milvus SDK 自己控制更清晰

### 9.3 不用 retriever 的原因

作者给出三个主要原因：

1. 直接用 `sentence-transformers` 更简单  
   否则还要适配自定义 embedding 类

2. 希望对 `Milvus` 检索过程做定制  
   例如：`top k`、过滤字段、相似度阈值等  
   LangChain 的封装太厚，不利于调试

3. 手动拆开每一步更方便定位问题  
   可以单独排查：
   - embedding 是否有问题
   - 检索是否有问题
   - prompt 是否有问题

同时便于后期扩展：

- 多轮上下文拼接
- 检索增强
- rerank
- fallback 逻辑

## 10. Agent 在这个项目中的作用

作者对 Agent 的总结可以压缩为：

**Agent 主要负责工具声明、工具注入，以及为未来多轮推理、工具链调用提供统一入口。**

具体哪个工具被调用：

- 是由模型提出 tool call
- 再由作者在 `generate` 中完成真正执行

也就是说：

- 保留了 Agent 的组织能力
- 同时保留了对 DeepSeek 接口和执行过程的完全控制

## 11. 作者遇到的主要挑战

### 11.1 Java 不适合灵活做 AI 组件调度

作者最初尝试在 Java 里做向量化和 LLM API 调用，但觉得不方便。  
主要原因：

- Java 没有成熟的 LangChain 生态
- 做 RAG、Prompt、嵌入模型调用要写很多逻辑

解决方案：

- Java 只保留主业务框架与对外 API
- 智能部分交给 Python FastAPI 子服务

### 11.2 LangChain 不兼容 DeepSeek 接口

解决方案：

- 自己写模型包装器
- 继承 `BaseChatModel`
- 重写关键调用逻辑
- 手动处理请求格式、响应格式、function call 检测与执行
- 最后再包装成 LangChain 消息对象返回

作者认为这样做后：

- 绕过了官方限制
- 兼容性更强
- 调试能力更强

## 12. 作者提到的优化点

### 12.1 RAG 优化

- 自己控制向量构建与搜索流程
- 没有使用 LangChain Retriever
- 查准率更可控
- Prompt 中加入原始问答内容作为 context
- 提升稳定性和准确性

并且为未来留下扩展点：

- query rewrite
- 多轮记忆
- source 引用标注

### 12.2 Function Call 优化

- 不把函数执行完全交给 LangChain 自动调度
- 自己执行函数
- 更方便加入日志、兜底策略、错误处理

### 12.3 工程化接口设计

- 工具函数支持对接外部 Java 接口
- 未来接 CRM 系统更方便
- 接口结构统一为 JSON Schema
- 有助于提高模型识别精度，减少误判

## 13. 适合 AI 复刻的最小目标

如果让 AI 复刻这个项目，目标应限定为：

- 做一个可运行的 POC
- 保留 Java + Python 解耦架构
- 保留“路由 -> FAQ/RAG -> function call”主链路
- 不要求完全还原视频未展示的业务细节

## 14. 明确已知、但视频未给出的信息

以下信息在字幕中**没有被明确说清**，复刻时需要 AI 自行决定，但不应假装“原视频明确给过”：

- Java 使用的具体框架版本
- Python 使用的具体依赖版本
- DeepSeek 具体模型名
- FAQ 示例数据的完整结构
- 工单类本地函数的完整列表
- 前端形态
- Java 返回前端的具体协议字段
- Python 返回 Java 的统一 JSON 结构字段
- Milvus 的 collection / index 具体参数
- Prompt 的完整模板文本
- 错误处理与重试机制的具体实现
- 是否有鉴权、日志、监控、缓存

## 15. 可直接喂给 AI 的复刻指令

下面这段可以直接复制给另一个 AI：

```text
请根据以下项目说明，复刻一个“可运行的 POC”，而不是生产级系统。

要求：
1. 只能依据说明中明确提到的信息实现，不要假装原项目说过未提及的细节。
2. 对缺失细节可以自行做最小化实现，但必须显式标注“这是为了让 POC 可运行而补的默认实现，不代表原视频明确说明”。
3. 保留以下核心结构：
   - Java 负责业务主框架与请求转发
   - Python FastAPI 负责智能逻辑
   - Python 入口先走 hybrid router
   - 路由结果分为 FAQ / flow / unknown
   - FAQ 走手写 RAG 链
   - flow 走 LangChain Agent + 自定义 DeepSeek 模型包装器 + 本地工具执行
4. RAG 部分不要使用 LangChain Retriever，按“本地 embedding + Milvus SDK + 手写检索 + Prompt 拼接”的思路实现。
5. Function call 部分要体现：
   - 自定义 BaseChatModel 子类
   - 工具注册
   - tool_func_map
   - JSON Schema 工具定义转换
   - 手动解析函数调用并执行
6. 输出时请给出：
   - 项目目录结构
   - Java 端职责
   - Python 端职责
   - 核心接口定义
   - 关键代码骨架
   - 启动步骤
   - 哪些部分是原视频明确提到的
   - 哪些部分是为了让 POC 运行而自行补的默认实现

项目说明如下：

[在这里粘贴本文件第 1 到第 14 节内容]
```

