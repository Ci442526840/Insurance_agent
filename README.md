# 安心保 · 智能保险顾问平台

> 一个集「保险产品商城 + AI 智能顾问 + RAG 条款问答 + 保单理赔查询 + 投保流程」于一体的全栈演示项目。用户可通过自然语言描述自身画像与预算，由智能顾问检索产品与条款、生成组合方案、确认后保存，并可完成投保演示与保单理赔查询。

---

## 目录

- [一、项目概述](#一项目概述)
- [二、系统架构](#二系统架构)
- [三、核心业务功能](#三核心业务功能)
- [四、AI Agent 体系](#四ai-agent-体系)
- [五、RAG 知识库](#五rag-知识库)
- [六、数据库设计](#六数据库设计)
- [七、API 接口清单](#七api-接口清单)
- [八、部署与运维](#八部署与运维)
- [九、快速开始](#九快速开始)

---

## 一、项目概述

### 1.1 项目定位

安心保是一个保险领域的智能服务演示平台，面向两类使用场景：

| 场景 | 说明 |
|---|---|
| **产品商城** | 访客可按险种浏览、筛选、查看在售保险产品与产品亮点，无需登录 |
| **智能顾问** | 登录用户与 AI 顾问对话，完成需求分析、产品推荐、条款问答、方案保存、投保演示、保单与理赔查询 |

### 1.2 核心能力

- **自然语言咨询**：用户用一句话描述年龄、职业、预算、关注风险，AI 主动追问补全画像。
- **产品智能推荐**：基于用户画像查询候选产品，组合重疾 / 医疗 / 寿险 / 意外方案。
- **条款可溯源问答**：基于 RAG 检索真实保险条款作答，回答附带可点击的条款引用与原文抽屉。
- **人机协同方案确认**：保存方案前通过 LangGraph `interrupt` 暂停，等待用户「确认 / 调整」。
- **保单与理赔查询**：查询本人保单、理赔进度、理赔流程与所需材料，数据严格按用户隔离。
- **端到端投保演示**：五步投保流程，支付为纯前端虚拟流程，不产生真实订单或保单。

### 1.3 技术栈

| 层次 | 技术 |
|---|---|
| 前端 | React 18、TypeScript 5.6、Vite 6、Ant Design 5 |
| 后端 | Python 3.14+、FastAPI、SQLAlchemy 2（asyncpg）、Pydantic 2 |
| AI 编排 | LangChain 1.x、LangGraph（StateGraph / interrupt / checkpointer） |
| 大模型 | DashScope 兼容 OpenAI 接口（可切换 DeepSeek 等） |
| 向量模型 | 硅基流动 `BAAI/bge-m3`（1024 维） |
| 重排模型 | 硅基流动 `BAAI/bge-reranker-v2-m3`（Milvus 服务端调用） |
| 文档解析 | MinerU（PDF → Markdown） |
| 业务库 | PostgreSQL 16 |
| 向量库 | Milvus standalone v3.0.6 |
| 对象存储 / 元数据 | MinIO、etcd v3.5.13 |
| 容器化 | Docker Compose |
| 认证 | JWT Bearer（HS256）+ pwdlib argon2id 密码哈希 |

---

## 二、系统架构

### 2.1 整体架构

```mermaid
flowchart TB
    subgraph FE["前端（React + Vite）"]
        H[产品商城首页]
        A[登录/注册弹窗]
        AD[智能顾问工作台]
        AP[投保流程页]
    end

    subgraph BE["后端 agent-service（FastAPI）"]
        API[REST API 路由层]
        CHAT[SSE 流式对话]
        ORCH[LangGraph 编排器]
        subgraph WF["工作流"]
            REC[保险推荐]
            CLM[理赔工作流]
            CHI[闲聊]
            HAND[转人工]
            FB[兜底]
        end
        RAG[RAG 检索层]
        SVC[业务 Service 层]
    end

    subgraph DATA["数据与基础设施"]
        PG[(PostgreSQL<br/>业务库 + Checkpoint)]
        MIL[(Milvus<br/>条款向量)]
        MIN[(MinIO<br/>对象存储)]
        ETCD[(etcd<br/>元数据)]
    end

    subgraph EXT["外部服务"]
        LLM[大模型服务<br/>DashScope/DeepSeek]
        SF[硅基流动<br/>Embedding + Rerank]
        MU[MinerU<br/>PDF 解析]
    end

    H --> API
    A --> API
    AD --> CHAT
    AP --> API
    API --> SVC
    CHAT --> ORCH
    ORCH --> WF
    REC --> RAG
    REC --> SVC
    CLM --> SVC
    CLM --> RAG
    WF --> LLM
    RAG --> MIL
    RAG --> SF
    SVC --> PG
    ORCH --> PG
    MIL --> MIN
    MIL --> ETCD
    RAG -.索引构建.-> MU
```

### 2.2 服务编排（Docker Compose）

| 服务 | 镜像 | 作用 |
|---|---|---|
| `postgres` | postgres:16 | 业务数据与 LangGraph 对话状态持久化 |
| `etcd` | quay.io/coreos/etcd:v3.5.13 | Milvus 元数据与协调 |
| `minio` | cgr.dev/chainguard/minio | Milvus 对象存储后端 |
| `milvus-volume-init` | milvusdb/milvus:v3.0.6 | 一次性初始化数据卷属主 |
| `milvus` | milvusdb/milvus:v3.0.6 | 向量检索与服务端重排 |
| `attu` | zilliz/attu:v3.0.0 | Milvus 可视化管理（可选） |
| `agent-service` | 本地构建 | FastAPI 后端 + AI Agent |
| `frontend` | 本地构建 | React 前端静态站点 |

服务通过 `depends_on` + 健康检查串联启动顺序，确保数据库、向量库就绪后再启动业务服务。

---

## 三、核心业务功能

### 3.1 用户认证（`modules/auth`）

开放注册，登录态使用 JWT Bearer Token。

| 接口 | 方法 | 功能 |
|---|---|---|
| `/api/v1/auth/register` | POST | 用户名 + 邮箱 + 密码 + 昵称注册，密码 argon2id 哈希后入库，直接返回 Token |
| `/api/v1/auth/login` | POST | 用户名 + 密码校验，签发 Token |
| `/api/v1/auth/me` | GET | 获取当前登录用户信息 |

**实现要点**
- 密码哈希：`pwdlib` 的 argon2id；注册时校验用户名 / 邮箱唯一性，冲突返回 409。
- Token：HS256 签名，载荷含 `user_id`、`username`、`exp`，默认有效期 24 小时。
- 认证依赖 `get_current_user` 优先解析 `Authorization: Bearer <token>`；兼容过渡期的 `x-user-id` 请求头（由 `AUTH_ALLOW_HEADER_FALLBACK` 控制，生产建议关闭）。
- 前端将 Token 存入 localStorage，所有业务请求统一注入 Bearer 头；Token 失效自动跳回登录。

### 3.2 产品商城（`modules/product` + 前端 `HomePage`）

| 接口 | 方法 | 功能 |
|---|---|---|
| `/api/v1/products` | GET | 产品分页列表，支持 `category` 筛选、`page` / `page_size` 分页 |
| `/api/v1/products/candidates` | GET | 按险种列表 + 最低保费上限查询候选产品（供 Agent 推荐调用） |

**前端功能**
- 顶部导航、品牌标识、登录 / 退出入口。
- 险种分段筛选：全部 / 医疗险 / 重疾险 / 寿险 / 意外险。
- 产品网格 + 分页（每页 6 款），加载骨架屏、错误重试、空状态。
- 产品详情弹窗：承保公司、险种、适合人群、保费参考、产品亮点，可「咨询顾问」跳转。
- 内置 12 款种子产品，覆盖 4 个险种（详见 [6.2 产品与费率](#62-产品与费率)）。

### 3.3 会话管理（`modules/chat_threads`）

| 接口 | 方法 | 功能 |
|---|---|---|
| `/api/v1/chat-threads` | POST | 新建会话（默认标题「保险咨询」） |
| `/api/v1/chat-threads` | GET | 当前用户的会话列表 |
| `/api/v1/chat-threads/{id}/messages` | GET | 会话消息详情（含 interrupt 状态） |
| `/api/v1/chat-threads/{id}` | PATCH | 重命名会话 |
| `/api/v1/chat-threads/{id}` | DELETE | 删除会话（同时清理 Checkpoint 状态） |

所有接口均按 `user_id` 隔离，用户只能访问自己的会话。

### 3.4 智能顾问对话（`modules/chat`）

| 接口 | 方法 | 功能 |
|---|---|---|
| `/api/v1/chat` | POST | SSE 流式对话，返回 `message` / `additional_info` / `interrupt` / `done` / `error` 事件 |

**链路说明**
1. 校验会话归属，构造图输入（普通消息，或 interrupt 决策的 `Command(resume=...)`）。
2. 以 `thread_id` 作为 LangGraph Checkpoint 键，`user_id` 通过顶层 `context` 注入（不进入 state、不暴露给大模型）。
3. `astream_events` 流式输出，独立等待事件 + 定时心跳注释，单个工具异常降级不中断整条对话。
4. 从最终状态补充 `additional_info`（保单 / 理赔 / 转人工卡片）与待确认 interrupt；顾问工具的条款引用与候选产品从本轮 `ToolMessage` 还原后合并下发（`app/agents/extra_info.py`）。

**前端工作台（AdvisorPage）**
- 左侧会话列表：新建、切换、重命名、删除。
- 右侧聊天区：Markdown 渲染、流式逐字输出、引用角标与条款抽屉。
- 方案确认卡片（见 [4.5 人机协同](#45-人机协同interrupt)）。
- 产品卡片带投保状态（未投保 / 投保中 / 已投保）与「去投保 / 继续投保」入口；缺方案 ID 时用产品 ID 派生虚拟 ID 进入演示投保。
- 理赔卡片展示理赔号、状态、类型、金额、提交 / 更新时间与状态说明。
- 401 统一拦截 → 会话过期处理。

### 3.5 保险方案管理（`modules/insurance_plan`）

| 接口 | 方法 | 功能 |
|---|---|---|
| `/api/v1/insurance-plans` | GET | 当前用户的方案列表 |
| `/api/v1/insurance-plans/{id}` | GET | 方案详情（含产品项） |

方案由 AI 顾问在用户确认后通过 `save_insurance_plan` 工具创建，包含方案名称、摘要、被保人画像、年缴预算、产品项（产品 ID、优先级、推荐理由、预算）。方案项与方案整体均带投保状态，前端据此展示投保进度。

### 3.6 保单与理赔（`modules/policy` / `modules/claim`）

| 接口 | 方法 | 功能 |
|---|---|---|
| `/api/v1/policies` | GET | 保单分页列表 |
| `/api/v1/policies/{id}` | GET | 保单详情（按 ID） |
| `/api/v1/policies/by-number/{no}` | GET | 保单详情（按保单号） |
| `/api/v1/claims` | GET | 理赔记录分页列表，支持按保单 / 理赔号筛选 |
| `/api/v1/claims/{id}` | GET | 理赔详情（按 ID） |
| `/api/v1/claims/by-number/{no}` | GET | 理赔详情（按理赔号） |
| `/api/v1/claim-guides/{policy_id}` | GET | 按保单查询理赔指引（流程、材料、申请表） |

所有查询强制按 `user_id` 过滤，防止越权访问他人保单 / 理赔。

### 3.7 投保流程（前端 `ApplicationPage`）

五步演示流程：**保费试算 → 客户告知 → 健康告知 → 保单信息 → 确认支付**。

- 从产品卡片携带 `product_id` / `plan_id` / `item_id` 进入；候选产品缺后两者时由前端派生虚拟 ID。
- 演示版本每步无需填写，点击「下一步」推进；末步「支付（演示）」为本地模拟，不调用后端接口。
- 支付成功后展示演示结果提示，不改动真实方案项或保单状态。

> 说明：投保与支付均为教学演示流程，不涉及真实支付、订单、保单状态或保险公司接口。

---

## 四、AI Agent 体系

### 4.1 意图路由（`orchestrator` + `intent_router`）

主图入口 `route` 节点判断用户消息应交给哪个工作流，共 5 类意图：

| 意图 | 含义 | 示例 |
|---|---|---|
| `recommendation_plan` | 产品咨询、条款、推荐、方案与投保 | 「帮我推荐重疾险」「达尔文12号等待期多久」 |
| `claim` | 保单查询、报案、理赔责任 / 材料 / 流程 / 进度 | 「我有哪些保单」「理赔审核到哪了」 |
| `human_handoff` | 投诉、高风险或明确要求人工 | 「转人工」「我要投诉」 |
| `chitchat` | 与保险无关的普通聊天 | 「你好」「谢谢」 |
| `fallback` | 无法判断意图 | 「那个东西怎么样」 |

路由策略：**规则优先 + LLM 兜底**。
- 简单寒暄（你好 / 谢谢 / 再见）用正则直接命中并返回固定回复，不调用模型。
- 明确的转人工 / 投诉关键词、保守的模糊问法用规则识别。
- 其余交给大模型结构化输出（`RouteResult`）判断；模型异常时降级为 `fallback`。
- 路由时结合「上一轮工作流 + 上一轮 AI 回复」作为上下文，提升多轮判断准确性。

```mermaid
flowchart LR
    IN[用户消息] --> RT{route 意图路由}
    RT -->|recommendation_plan| R[保险推荐工作流]
    RT -->|claim| C[理赔工作流]
    RT -->|chitchat| H[闲聊工作流]
    RT -->|human_handoff| HO[转人工节点]
    RT -->|fallback| F[兜底节点]
    F -->|连续<3次| F
    F -->|连续>=3次| HO
    R --> END[END]
    C --> END
    H --> END
    HO --> END
```

### 4.2 保险推荐工作流（`insurance_advisor`）

基于 LangChain `create_agent` 构建的 ReAct 智能体，系统提示词约束其行为：
- 信息不足时先追问，形成用户画像。
- 推荐方案必须先查候选产品，再组合推荐，最后调用 `save_insurance_plan` 保存。
- 回答条款问题必须先检索条款，结果不足时改写查询词重试，禁止编造。
- 回答简短精确。

三个业务工具：

| 工具 | 功能 |
|---|---|
| `query_candidate_products` | 按险种 + 保费条件查候选产品，每险种默认 5 款 |
| `retrieve_insurance_clause` | 按问题 + 产品 ID 检索条款，返回来源、相关度、是否需改写；后端异常时降级为空结果并提示「如实告知用户暂无法查询」，避免中断对话 |
| `save_insurance_plan` | 保存前 `interrupt` 等待确认，通过后写入方案与产品项 |

### 4.3 理赔工作流（`claim_workflow`）

独立子图，采用「槽位抽取 → 工具执行 → 结构化回答」三段式：

```mermaid
flowchart LR
    S([START]) --> AN[analyze<br/>槽位抽取]
    AN -->|需要查询| T[tools<br/>理赔工具集]
    AN -->|直接回答| A[answer<br/>结构化回答]
    T --> A
    A --> E([END])
```

- **analyze**：从本轮消息抽取 `policy_number` / `claim_number` / `product_id` / `claim_type` / `requested_tool`；模型失败时用正则规则兜底；从其他工作流进入时清空旧槽位。
- **should_use_tools**：按槽位决定是否调用工具；理赔指引缺产品 ID 时直接回答并引导用户补充。
- **answer**：仅基于保单、理赔记录与条款引用作答，承诺「不承诺赔付、不编造材料」；模型失败时用结构化数据兜底回复；将 `policies` / `claims` / `clause_sources` 写入 `additional_info` 供前端渲染卡片。

三个理赔工具：

| 工具 | 功能 |
|---|---|
| `query_user_policies` | 查本人保单列表 / 详情 |
| `query_user_claims` | 查本人理赔记录 / 进度 |
| `retrieve_claim_guide` | 按产品查理赔流程、材料、申请表；先校验用户是否持有该产品保单 |

### 4.4 闲聊 / 转人工 / 兜底

- **闲聊（`chichat`）**：处理问候、致谢、告别等社交性对话。
- **转人工（`handoff`）**：生成转人工摘要卡片（原因 + 用户问题），前端展示「等待人工接入」。一期不创建工单表。
- **兜底（`fallback`）**：无法识别意图时给出引导式追问；连续 3 次识别失败自动升级到人工。

### 4.5 人机协同（interrupt）

`save_insurance_plan` 工具通过 LangGraph `interrupt` 实现 human-in-the-loop：

1. Agent 生成方案后调用工具，图执行暂停并向前端推送 `interrupt` 事件（含方案明细、`confirm_info`、`action: [approve, reject]`）。
2. 前端展示方案确认卡片，用户可「确认保存」或「继续调整」（需填写原因）。
3. 用户决策通过 `/api/v1/chat` 以 `Command(resume=decision)` 恢复图执行；resume 时工具重放不再重复暂停。
4. 批准则写入方案，拒绝则返回拒绝原因给 Agent 继续调整。

### 4.6 上下文与安全

- **上下文裁剪（`ContextTrimMiddleware`）**：按 `AGENT_CONTEXT_MAX_TOKENS` 限制历史消息长度，防止上下文超限。
- **工具审计（`audit_tool`）**：记录工具调用的用户、参数、耗时、状态；对手机号、证件号、密码、Token 及保单号 / 理赔号递归脱敏，避免敏感信息进入日志。
- **身份隔离**：所有工具的 `user_id` 只来自运行时 Context，绝不接受大模型参数传入，杜绝越权。

---

## 五、RAG 知识库

### 5.1 索引构建（`rag/pipeline`）

```mermaid
flowchart LR
    PDF[保险条款 PDF] --> MU[MinerU 解析]
    MU --> OPT[LLM 优化 Markdown<br/>修正标题层级]
    OPT --> SPLIT[父子块切分]
    SPLIT -->|子块 500字/重叠50| MIL[(Milvus<br/>向量 + BM25)]
    SPLIT -->|父块 章节级| PG[(PostgreSQL<br/>ParentChunk)]
    EMB[硅基流动 bge-m3] --> MIL
```

1. **解析**：MinerU 将条款 PDF 转为 Markdown。
2. **优化**：LLM 修正 PDF 表格解析导致的标题编号错乱，要求从一级标题逐层递增、不改写条款正文。
3. **切分**：Markdown 按标题切父块（章节级），递归切分器按 500 字 / 50 字重叠切子块，并把章节路径拼入子块内容保证语义完整。
4. **存储**：子块存入 Milvus（向量 + BM25 混合检索），父块存入 PostgreSQL。切换向量模型后需重建索引。

### 5.2 检索问答（`rag/retriever`）

1. 用户问题经 Milvus 混合检索（向量 + 关键词），先召回子块（`child_k ≥ 8`，`fetch_k=20`）。
2. 同一父块命中的多个子块取最高重排分数，聚合到父块。
3. 按相关度阈值过滤，父块 TopK 控制在 3–5。
4. 服务端重排由 Milvus 调用硅基流动 `bge-reranker-v2-m3`，凭据通过 `user.yaml` 注入，不硬编码在代码里。
5. 重排相关度低于 `refine_threshold` 时返回 `need_refine=true`，提示 Agent 改写查询词重试。

---

## 六、数据库设计

### 6.1 表清单

| 分组 | 表 | 说明 |
|---|---|---|
| 账户 | `users` | 用户账户、argon2id 密码哈希、状态 |
| 产品 | `products` | 在售保险产品（险种、公司、保费区间、亮点） |
| 费率 | `rate_table_files`、`rate_plans`、`rate_table_items` | 费率文件、费率计划、结构化费率明细 |
| 试算 | `premium_quotes`、`product_pricing_schemas`、`insurer_api_adapters`、`product_pricing_bindings` | 保费试算结果、动态表单 Schema、保险公司适配器、绑定关系 |
| 订单 | `orders` | 投保订单、幂等键、状态 |
| 方案 | `insurance_plans`、`insurance_plan_items` | 用户保存的组合方案及产品项、投保状态 |
| 保单理赔 | `policies`、`claims` | 教学保单、理赔案件与进度 |
| 知识库 | `ParentChunk`（ORM） | RAG 父块，子块存于 Milvus |
| 系统 | `app_metadata`、LangGraph Checkpoint 表 | 初始化标记、对话状态持久化 |

### 6.2 产品与费率

- **产品**：内置 12 款种子产品，险种约束为 `medical` / `critical_illness` / `accident` / `life`。
- **费率**：包含费率文件级记录、费率计划（6 种费率类型）、结构化费率明细（年龄 / 性别 / 职业 / 社保 / 缴费期 / 保障期等维度）。
- **动态试算**：产品可绑定试算表单 Schema 与保险公司适配器（mock / HTTP），支持 `table`、`demo_formula`、`mock_adapter`、`insurer_api`、`local_fallback` 五种试算模式。

### 6.3 演示数据

初始化 SQL 内置演示账号与业务数据：

| 数据 | 内容 |
|---|---|
| 演示账号 | `demo` / `demo123` |
| 保单 | `POL-DEMO-2026-0001`（生效中）、`POL-DEMO-2024-0002`（已过期） |
| 理赔 | `CLM-DEMO-2026-0001`（审核中）、`CLM-DEMO-2025-0002`（已赔付） |

初始化脚本幂等（`ON CONFLICT DO NOTHING` / `DO UPDATE`），已有数据库可通过迁移 SQL 修复演示账号密码。

---

## 七、API 接口清单

| 模块 | 前缀 | 接口 |
|---|---|---|
| 认证 | `/api/v1/auth` | `POST /login`、`POST /register`、`GET /me` |
| 产品 | `/api/v1/products` | `GET /`、`GET /candidates` |
| 会话 | `/api/v1/chat-threads` | `POST /`、`GET /`、`GET /{id}/messages`、`PATCH /{id}`、`DELETE /{id}` |
| 对话 | `/api/v1/chat` | `POST /`（SSE 流式） |
| 方案 | `/api/v1/insurance-plans` | `GET /`、`GET /{id}` |
| 保单 | `/api/v1/policies` | `GET /`、`GET /{id}`、`GET /by-number/{no}` |
| 理赔 | `/api/v1/claims` | `GET /`、`GET /{id}`、`GET /by-number/{no}` |
| 理赔指引 | `/api/v1/claim-guides` | `GET /{policy_id}` |
| 健康 | `/health` | `GET /` |

> 除认证接口与产品列表 / 候选查询外，其余接口均需 Bearer Token。

---

## 八、部署与运维

### 8.1 一键配置

`deploy/configure.py` 用于一键写入 SiliconFlow 配置，仅依赖 Python 标准库：

```bash
python deploy/configure.py --siliconflow-key '<你的 SiliconFlow Key>'
```

脚本做三件事：
1. 生成 / 更新 `agent-service/.env`：切换向量模型为 `BAAI/bge-m3`，写入 Embedding 与重排 Key。
2. 生成 / 更新 `deploy/milvus/user.yaml`：从模板生成，写入 Milvus 服务端重排凭据。
3. 生成 / 更新 `deploy/.env`：基础设施密码与端口。

支持 `--dry-run` 预演、交互式输入、幂等更新；脚本会自动处理 `user.yaml` 被 Docker 误建为目录、缩进错误等情况，并对密钥脱敏显示。

> 注意：`user.yaml` 含密钥，已被 `.gitignore` 忽略，不会入库。部署前必须先生成它再启动 Milvus。

### 8.2 启动与重建索引

```bash
cd ~/opt/Insurance_agent
docker compose -f deploy/docker-compose.yml up -d --build

# 切换向量模型后重建 RAG 索引
docker compose -f deploy/docker-compose.yml exec agent-service \
  /opt/venv/bin/python scripts/ingest_rag.py
```

### 8.3 关键配置

| 配置项 | 说明 |
|---|---|
| `DASHSCOPE_*` | 大模型接口（Key / 模型名 / Provider / Base URL） |
| `EMBEDDING_*` | 向量模型（Provider / Base URL / Key / 模型名 / 维度） |
| `SILICONFLOW_API_KEY` | 重排模型凭据（同时写入 `user.yaml`） |
| `MINERU_TOKEN` | MinerU PDF 解析令牌 |
| `JWT_SECRET` | JWT 签名密钥（生产必须替换） |
| `AUTH_ALLOW_HEADER_FALLBACK` | 是否允许 `x-user-id` 过渡头（生产建议 false） |
| `AGENT_CONTEXT_MAX_TOKENS` | Agent 上下文最大 token 数 |
| `RAG_TOP_K` / `RAG_*_THRESHOLD` | 检索条数与相关度阈值 |

所有敏感配置均通过 `.env` 注入并已被 Git 忽略。

---

## 九、快速开始

### 9.1 本地开发

```bash
# 后端
cd agent-service
uv sync
uv run uvicorn app.main:app --reload --port 8001

# 前端
cd frontend
npm install
npm run dev
```

### 9.2 演示账号

| 用户名 | 密码 |
|---|---|
| `demo` | `demo123` |

也可直接在登录弹窗注册新账号（开放注册）。

### 9.3 建议体验路径

1. 首页浏览产品，按险种筛选并查看产品详情。
2. 登录（或注册），进入「智能顾问」。
3. 输入画像，例如：`30岁，程序员，有房贷，预算每年2万，担心收入中断`。
4. 按提示补充信息，查看 AI 推荐的组合方案。
5. 提问条款问题（如「达尔文12号的等待期多久」），回答句末带 `[ref-001]` 角标，点击角标或「引用来源」查看条款原文抽屉。
6. 确认保存方案，或直接从推荐的产品卡片点「去投保」→ 走完五步 → 点「支付（演示）」完成虚拟投保。
7. 向顾问提问「我有哪些保单」「理赔审核到哪了」，查看保单卡片与理赔进度卡片（演示数据挂在 demo 账号）。

---

> **免责声明**：本项目为教学演示用途，产品信息、费率与理赔数据均为示例，具体保障责任以保险合同和实际投保页面为准。
