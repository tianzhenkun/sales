# 获客系统整体架构与阶段状态

## 文档定位

本文是获客系统的 **主架构交接文档**。后续如果每个阶段单独开启新会话，新会话应先阅读本文，再进入对应阶段设计或实现。

本文承担三件事：

1. 说明当前已经完成什么、还没有完成什么。
2. 固定系统整体边界，避免每个阶段重新发明架构。
3. 给每个阶段明确输入、输出、准入条件、完成标准和禁止事项。

如果后续阶段设计发现本文与真实代码或真实实验结果不一致，应先更新本文，再继续设计或实现。

## 当前结论快照

| 问题 | 结论 |
| --- | --- |
| 当前工程主线 | 已迁移到 `/Users/tzk/Project/LingChen/sales` 的 `app/plugin/module_sales`，旧 `sales_icp_app` 只作为历史原型和验证来源 |
| ICP 阶段是否完成 | 按当前模块职责看已完成：自然语言解析、启动校验、ICP 存储、统一 requirements、补充接口、结构测试都已落地 |
| 当前系统是否已经能找客户 | 还不能完整找客户。当前完成 ICP Builder、Search Context Preview、固定搜索结果样本的 Search Run Report；没有真实搜索执行、真实搜索结果明细入库、审核导出 |
| 下一阶段是什么 | S3：接入真实搜索 provider 前的 query/provider 方案确认 |
| 下一阶段是否直接接真实搜索源 | 可以开始评估 provider，但仍应先控制预算、超时、失败原因和样本集，不应直接做全自动搜索 |
| 架构是否可称为最佳实践 | 不能。它是适合 MVP 验证的风险受控方案，最终效果必须由真实搜索和人工审核数据验证 |

## 新脚手架迁移状态

当前闭环已按新脚手架插件规范迁移到 `app/plugin/module_sales`：

- `domain/` 保留 ICP、Search Context、Search Run Report、公司证据画像等核心判断逻辑。
- `model.py` 定义最小三表：`sales_task`、`sales_task_icp`、`sales_search_run`。
- `crud.py` 通过 `CRUDBase.raw_*` 使用原生 SQL 访问数据库，不再保留旧项目的 `psycopg` 直连层。
- `service.py` 串起 parse、continue、search context preview、search run preview，并把 Search Run Report 保存到 `sales_search_run.report_json`。
- `controller.py` 由动态路由发现注册到 `/sales/...`。

## 状态定义

| 状态 | 含义 |
| --- | --- |
| 已完成 | 当前仓库已有代码、表结构、接口、页面或测试支撑 |
| 已完成一次 | 有历史验证产物，但当前环境不一定能立即复跑 |
| 待完成 | 设计方向明确，但当前仓库尚未实现 |
| 待确认/待完成 | 需要先做产品或技术选型，再实现 |
| 不建议 V1 做 | 不是永远不做，而是不适合放进首个验证闭环 |

## 不可变约束

以下约束是后续阶段必须遵守的系统边界：

1. `sales_task_icp.icp_content` 保存用户明确表达的 ICP 条件本体，不保存默认值和扩词；`required`、`excluded`、`preferred` 是兼容视图，`requirements` 是后续扩词、证据和公司画像的主引用结构。
2. 默认市场、默认客户类型、默认联系人角色、默认噪声词只能进入搜索执行计划，不能回写到 ICP。
3. AI 可以做语义解析、抽取、总结、解释，但不能自由控制主流程状态机。
4. 没有来源 URL、没有命中证据、命中 `excluded` 硬冲突的候选，不能进入正式候选列表。
5. V1 不做自动触达、自动冷启动外呼、复杂联系人 enrichment waterfall、CRM 深度同步。
6. 每一步必须有质量门槛、失败原因和回退或停止路径，不能为了跑完流程而继续执行。

## 术语表

| 术语 | 定义 | 是否已实现 |
| --- | --- | --- |
| ICP | 用户明确表达的搜索约束，包含 `required`、`excluded`、`preferred` 兼容视图和统一 `requirements` | 已实现 |
| startup_feedback | 启动校验反馈，判断是否缺少产品/服务/品类/行业/业务方向 | 已实现 |
| Attribute Policy | 基础属性策略配置，只覆盖通用、基础、需要特殊处理的属性，例如产品/服务/行业、目标市场、客户类型、联系人角色 | 已实现 |
| Search Context | 基于 ICP 和基础属性策略生成搜索可用表达，如翻译、别名、常用叫法、fallback 客户类型；不回写 ICP | 已实现 |
| Search Query | 可实际交给搜索 provider 的查询语句，后续阶段再由 Search Context 组合生成 | 待完成 |
| Search Provider | 外部搜索源或内部搜索适配器，例如 Google/Bing/SerpAPI/Tavily | 待确认/待完成 |
| Search Result | provider 返回或 fixture 输入的原始网页结果，V1 Preview 接收 `url/title/snippet/page_text/company_website` | 已实现 Preview / 待真实 provider |
| Candidate | 候选公司或候选官网，按公司 domain 作为 V1 主要去重依据 | 已实现 Preview / 待入库 |
| Evidence | 候选命中 ICP 的证据，必须包含来源 URL、需求 ID、证据文本 | 已实现 Preview / 待入库 |
| Review | 人工审核候选，支持 approve/reject，为效果评估提供反馈 | 待完成 |

## 总体架构图

```mermaid
flowchart TD
    U["用户输入自然语言获客需求"] --> UI["新脚手架 module_sales 接口<br/>状态：已完成"]

    UI --> API_PARSE["POST /sales/tasks/parse<br/>状态：已完成"]
    API_PARSE --> SVC_CREATE["create_task_from_prompt<br/>状态：已完成"]
    SVC_CREATE --> LLM["DeepSeek 语义解析<br/>状态：已完成"]

    LLM --> GUARD["结构守门 normalize_icp_content<br/>字段隔离 / 去空 / 去重 / requirements<br/>状态：已完成"]
    LLM --> STARTUP["启动校验 startup_feedback<br/>只校验产品/服务/行业<br/>状态：已完成"]

    GUARD --> ICP_DB["sales_task_icp.icp_content<br/>三类数组兼容视图 + requirements<br/>状态：已完成"]
    STARTUP --> TASK_DB["sales_task<br/>raw_prompt / status / startup_feedback<br/>状态：已完成"]

    TASK_DB --> READY{"canStart?"}
    ICP_DB --> READY

    READY -->|false| CONTINUE_API["补充启动项接口<br/>状态：已完成"]
    CONTINUE_API --> API_CONTINUE["POST /sales/tasks/{task_id}/continue<br/>状态：已完成"]
    API_CONTINUE --> ICP_DB
    API_CONTINUE --> TASK_DB

    READY -->|true| SEARCH_CONTEXT["Search Context Preview<br/>翻译 / 别名 / 常用叫法 / fallback<br/>状态：已完成"]
    SEARCH_CONTEXT --> CONTEXT_GATE{"上下文是否可用于搜索?<br/>状态：待完成"}
    CONTEXT_GATE -->|否| NEED_INPUT["要求用户补充目标或调整约束<br/>状态：待完成"]
    NEED_INPUT --> UI

    CONTEXT_GATE -->|是| RUN_REPORT["Search Run Report Preview<br/>固定搜索结果样本 -> 过程报告 + 候选证据画像<br/>状态：已完成V1"]
    RUN_REPORT --> PROFILE_GATE{"运行报告是否可复盘?<br/>状态：已完成V1"}

    CONTEXT_GATE -->|是| SEARCH_PROVIDER["真实搜索适配器<br/>状态：待确认/待完成"]
    SEARCH_PROVIDER --> RAW_RESULTS["原始搜索结果入库<br/>URL / title / snippet / source<br/>状态：待完成"]
    RAW_RESULTS --> RESULT_GATE{"是否得到足够唯一公司线索?<br/>状态：待完成"}
    RESULT_GATE -->|否| SEARCH_CONTEXT

    RESULT_GATE -->|是| CANDIDATE_EXTRACT["候选公司抽取与去重<br/>company / domain / website<br/>状态：待完成"]
    CANDIDATE_EXTRACT --> EVIDENCE_SCORE["证据校验与评分<br/>required 命中 / excluded 排除 / preferred 加分<br/>状态：待完成"]
    EVIDENCE_SCORE --> EVIDENCE_GATE{"候选是否有可追溯证据?<br/>状态：待完成"}
    EVIDENCE_GATE -->|否| CANDIDATE_EXTRACT
    EVIDENCE_GATE -->|是| REVIEW_UI["候选线索审核页<br/>人工确认 / 排除 / 导出<br/>状态：待完成"]
    REVIEW_UI --> EXPORT["线索导出或进入后续触达<br/>状态：待完成"]

    classDef done fill:#e8f7ee,stroke:#16834a,color:#123524;
    classDef todo fill:#fff7e6,stroke:#b7791f,color:#4a2f04;
    classDef decision fill:#eef2ff,stroke:#4f46e5,color:#1f1f54;

    class UI,API_PARSE,SVC_CREATE,LLM,GUARD,STARTUP,ICP_DB,TASK_DB,CONTINUE_API,API_CONTINUE,SEARCH_CONTEXT,RUN_REPORT done;
    class NEED_INPUT,SEARCH_PROVIDER,RAW_RESULTS,CANDIDATE_EXTRACT,EVIDENCE_SCORE,REVIEW_UI,EXPORT todo;
    class READY,CONTEXT_GATE,PROFILE_GATE,RESULT_GATE,EVIDENCE_GATE decision;
```

## 阶段状态

| 阶段 | 目标 | 当前状态 | 依据 |
| --- | --- | --- | --- |
| ICP 解析 | 把自然语言需求拆成可执行、可验证的用户明确条件 | 已完成 | `POST /sales/tasks/parse`、`DeepSeek` 解析、`normalize_icp_content` 已实现 |
| 启动校验 | 判断任务是否具备最低启动条件 | 已完成 | 当前只要求 `product_or_service`，并通过 `startup_feedback` 返回缺失项 |
| ICP 存储 | 保存最终搜索约束 | 已完成 | `sales_task_icp.icp_content` 保存三类数组兼容视图和统一 `requirements` |
| 补充接口 | 允许调用方补齐启动项并继续 | 已完成 | `POST /sales/tasks/{task_id}/continue` 已实现；静态前端页未迁入新脚手架 |
| 结构测试 | 防止流程字段污染 ICP | 已完成 | `tests/test_constraint_schema.py` 已覆盖核心约束 |
| 真实模型黄金用例 | 验证模型输出与结构守门组合效果 | 已完成一次 | 真实 DeepSeek 50 条黄金用例已回归通过，50/50 passed |
| Search Context Preview | 从已就绪 ICP requirements 生成搜索可用表达，不回写 ICP、不生成最终 query | 已完成 | `POST /sales/tasks/{task_id}/search/context/preview` 已实现，输出 `items[requirement_id/requirement_type/attribute_key/original/terms]` |
| Search Context 离线效果验证 | 用固定搜索结果样本验证 Search Context 对候选识别的帮助 | 已完成一次 | 固定上下文 20 个任务、100 个结果级用例通过 100/100；真实 DeepSeek 历史复测通过 96/100 |
| 搜索运行报告 Preview | 用固定搜索结果样本生成过程报告、候选公司、证据、需求覆盖和诊断信息 | 已完成 | `POST /sales/tasks/{task_id}/search/run/preview` 已返回 Search Run Report，并保存到 `sales_search_run.report_json`；旧 `/evidence/preview` 兼容保留 |
| 搜索运行报告离线验证 | 用固定样本验证 candidate/uncertain/rejected 准入和过程报告结构 | 已完成一次 | 20 个任务、100 个结果级用例，fixture 验证通过 100/100 |
| Query 生成 | 基于 Search Context 组合搜索 query | 待完成 | 尚未实现 query 组合、预算、去重和质量门槛 |
| 搜索执行 | 调用外部搜索源获取网页结果 | 待确认/待完成 | 需要先确认搜索 provider |
| 候选客户抽取 | 从搜索结果抽公司、域名、网站 | 已完成 Preview / 待入库 | 当前只做离线预览，不写候选公司表 |
| 证据评分 | 给出匹配原因、排除原因和分数 | 已完成保守准入 / 待评分模型 | 当前先用 supported/unknown/conflicted 和 decision，不做复杂分数 |
| 证据价值校验 | 只让有来源、有命中原因、无排除冲突的候选进入审核 | 已完成 Preview / 待审核链路 | Preview 已实现 candidate/uncertain/rejected；尚未进入审核页 |
| 审核导出 | 页面审核候选线索并导出 | 待完成 | 当前新脚手架只完成后端闭环，尚未实现线索审核页面 |

## 阶段交接矩阵

| 阶段 | 目标 | 输入 | 输出 | 准入条件 | 完成标准 | 当前状态 |
| --- | --- | --- | --- | --- | --- | --- |
| S0 ICP Builder | 把自然语言需求变成稳定 ICP 输入契约 | `raw_prompt`、`tenant_id` | `sales_task`、`sales_task_icp.icp_content`、`startup_feedback` | 用户提交自然语言需求 | `icp_content` 含三类数组兼容视图和统一 `requirements`；`canStart` 可判断；缺启动项可补充 | 已完成 |
| S1 Search Context Preview | 把就绪 ICP requirements 转成搜索可用表达，不回写 ICP、不生成最终 query | `task_id`、`icp_content.requirements`、基础属性策略 | `items[requirement_id/requirement_type/attribute_key/original/terms]` | `canStart=true` | 能生成翻译、别名、常用叫法和 fallback 表达；默认策略不回写 ICP | 已完成 |
| S2 Offline Evidence Pipeline | 不接真实 provider，使用 fixture/fake provider 跑通结果、候选、证据和过程诊断 | ICP、Search Context、固定搜索结果样本 | Search Run Report：`run/input_snapshot/steps/retrieved_results/company_profiles/quality_summary/diagnostics` | S1 输出稳定 | 单测和 100 条 fixture 验证覆盖过程追踪、多产品正例、排除冲突、缺证据降级、fallback 不污染画像 | 已完成V1 |
| S3 Real Search Provider | 接入一个真实搜索 provider，保存真实结果并记录成本和失败原因 | S1 query、provider 配置 | 真实 `sales_search_result` | S2 离线链路通过 | 能稳定完成任务；失败有 error_code；能统计 provider 成本和耗时 | 待确认/待完成 |
| S4 Candidate Review | 前端展示候选、证据、排除原因，支持人工审核 | 候选、证据、评分结果 | approve/reject 审核记录、可导出候选 | S3 能产出真实候选 | 销售能判断候选是否值得联系；审核反馈可统计 | 待完成 |
| S5 Effect Evaluation | 用真实需求评估系统效果 | 多个真实任务、人工审核结果、成本数据 | 证据覆盖率、噪声率、人工接受率、单条有效线索成本 | S4 可审核 | 能判断是否进入 enrichment/CRM/触达阶段 | 待完成 |
| S6 Enrichment / Outreach | 补联系人、邮箱、CRM 同步、半自动触达 | 已审核候选 | 联系人数据、触达任务、CRM 记录 | S5 证明候选质量可用 | 合规、频控、退信、人工确认都具备 | 不建议 V1 做 |

## 核心数据契约

### ICP 输出契约

`icp_content` 是搜索阶段唯一可信的用户明确条件来源。三类数组保留用于兼容展示和旧逻辑；`requirements` 是后续 Search Context、Evidence、Company Profile 的主引用结构。

```json
{
  "required": ["用户明确表达且可执行、可验证的必须条件或查询目标"],
  "excluded": ["用户明确表达且可执行、可验证的排除条件"],
  "preferred": ["用户明确表达且可执行、可验证的偏好条件"],
  "requirements": [
    {
      "id": "req_001",
      "type": "required",
      "text": "用户原文需求点",
      "attribute_key": "product_or_service 或 null"
    }
  ]
}
```

禁止写入 `icp_content` 的内容：

- `canStart`
- `missing`
- `startupChecks`
- `rawPrompt`
- 默认客户类型
- 默认联系人角色
- 默认市场策略
- 搜索阶段推断出来的条件

### Search Context 输出契约

Search Context Preview 当前只按请求实时生成。它不改变 ICP，只输出后续搜索可用表达。

```json
{
  "task_id": 123,
  "status": "ready",
  "items": [
    {
      "requirement_id": "req_001",
      "requirement_type": "required",
      "attribute_key": "product_or_service",
      "original": "工业阀门",
      "terms": ["工业阀门", "industrial valve", "industrial valves"]
    },
    {
      "requirement_id": null,
      "requirement_type": "fallback",
      "attribute_key": "customer_type",
      "original": "进口商/贸易商",
      "terms": ["importer", "trading company"]
    }
  ]
}
```

`requirement_id` 指向 `icp_content.requirements`；`attribute_key` 可以为 `null`，用于支持没有匹配基础属性配置的临时需求点。`requirement_type=fallback` 表示系统默认搜索策略，不代表用户明确要求。
`fallback` 的 `terms` 也应转换成英文或海外搜索常用表达，否则对后续搜索价值不足。

### Search Run Report Preview 输出契约

Search Run Report Preview 不接真实搜索 provider。它接收固定搜索结果样本，输出一次搜索链路的可复盘 JSON，并在新脚手架中保存到 `sales_search_run.report_json`。候选公司证据画像只是报告中的 `company_profiles`，不是唯一产物。

```json
{
  "run": {
    "run_id": "run_001",
    "task_id": 123,
    "status": "completed",
    "mode": "fixture",
    "pipeline_version": "s2.v1"
  },
  "input_snapshot": {
    "raw_prompt": "找沙特工业阀门进口商",
    "icp_content": {},
    "search_context": {}
  },
  "steps": [
    {
      "step": "input_normalization",
      "status": "success",
      "input_result_count": 4,
      "accepted_result_count": 2,
      "rejected_input_count": 2,
      "rejected_input_reasons": {
        "missing_source_url": 1,
        "duplicate_source_url": 1
      }
    },
    {
      "step": "candidate_evidence_profile",
      "status": "success",
      "unique_domains": 2,
      "used_result_count": 1,
      "profile_count": 1,
      "decision_counts": {
        "candidate": 1,
        "uncertain": 0,
        "rejected": 0
      }
    }
  ],
  "retrieved_results": [
    {
      "result_id": "r_001",
      "source_url": "https://abcvalve.com/products",
      "source_domain": "abcvalve.com",
      "title": "Industrial Valves",
      "snippet": "ABC supplies industrial valves for customers in Saudi Arabia.",
      "company_domain": "abcvalve.com",
      "company_website": null,
      "used_in_profile": true,
      "reject_reason": null
    }
  ],
  "company_profiles": [
    {
      "company": {
        "domain": "abcvalve.com",
        "name": "ABC Valve Trading",
        "website": null
      },
      "requirement_coverage": [],
      "evidence": [],
      "conflicts": [],
      "decision": {
        "status": "candidate",
        "reason": "required 需求均有证据支持，未发现排除冲突。"
      }
    }
  ],
  "quality_summary": {
    "input_result_count": 4,
    "accepted_result_count": 2,
    "rejected_input_count": 2,
    "unique_domains": 2,
    "used_result_count": 1,
    "no_evidence_result_count": 1,
    "profile_count": 1,
    "candidate": 1,
    "uncertain": 0,
    "rejected": 0,
    "excluded_conflicts": 0
  },
  "diagnostics": {
    "weak_steps": [],
    "rejected_input_reasons": {},
    "errors": []
  }
}
```

V1 约束：

- `input_snapshot` 用于复盘，不代表会把默认策略回写到 ICP。
- `retrieved_results` 不保存长篇 `page_text`，只保留 URL、title、snippet、使用状态和丢弃原因。
- `evidence_text` 必须来自搜索结果 `title/snippet/page_text`，不能由模型编写。
- `supported` 和 `conflicted` 必须绑定 `evidence_ids`。
- 找不到证据时只能是 `unknown`，不能猜测。
- `fallback` 只用于搜索策略，不进入 `requirement_coverage`。
- 公司有多个产品服务时，只要用户目标产品有证据支持，其他产品不构成排除，除非用户明确排除。
- 当前不输出 `confidence`、成本、耗时、完整网页正文；这些等真实 provider 接入后再按需要补。

### Search Query 输出契约

后续阶段如果需要生成 query，应基于 Search Context 组合，不能直接改写 ICP。query 至少应包含：

```json
{
  "job_id": 1,
  "query_text": "\"工业阀门\" \"Saudi Arabia\" importer -jobs -recruitment",
  "provider": "unassigned",
  "priority": 1,
  "purpose": "覆盖产品和目标市场下的进口商候选",
  "angle": "market_customer_type",
  "required_terms": ["工业阀门"],
  "negative_terms": ["jobs", "recruitment"],
  "status": "ready"
}
```

query 不允许无限组合。V1 默认目标是 5-10 条高优先级 query，而不是覆盖所有理论组合。

### Candidate 与 Evidence 准入契约

候选进入正式审核前，至少要满足：

1. 有 `domain` 或明确公司官网 URL。
2. 能关联至少一个来源 URL。
3. 每个 `required` 需求都有 evidence 支持；否则只能是 `uncertain`。
4. 没有命中 `excluded` 的硬冲突。
5. 能解释为什么进入候选，不能只有 AI 综合分。

## S2 已完成边界

S2 Offline Evidence Pipeline 已完成 V1。它不是机械地把 `ICP -> Query -> 搜索 -> 抽取 -> 评分 -> 导出` 全部跑完，而是先用固定搜索结果样本验证候选、证据、排除逻辑和过程诊断。

ICP 的产物已经是输入契约，后续模块应该只读取它，不要把默认搜索策略或搜索过程中的推断回写到 `icp_content`。搜索阶段可以使用默认策略做执行扩展，但不能把这些扩展伪装成用户明确条件。

### 设计原则

| 原则 | 含义 | 反例 |
| --- | --- | --- |
| 固定价值链路，不固定无意义动作 | 系统稳定推进“能否找到真实、匹配、可联系的客户” | 为了完成流程强行生成大量 query |
| 每一步必须有产出门槛 | 进入下一步前要验证是否有可用结果 | 没有唯一公司域名也继续评分 |
| 每一步允许回退或停止 | 结果不好时回到计划或 query，而不是硬跑完 | 搜索全是招聘页仍继续入候选 |
| AI 做局部判断，代码控制流程 | AI 负责抽取、总结、解释；状态机、预算、重试由代码控制 | 让大模型自由决定下一步要不要搜索 |
| 证据优先于分数 | 候选客户必须能解释为什么匹配 | 只有一个综合分，没有来源和命中条件 |

### 价值判断链路

```text
是否有足够明确的目标？
-> 能否生成搜索可用表达？
-> 能否从搜索结果样本中抽取真实候选？
-> 能否找到真实公司或官网？
-> 公司是否匹配 ICP？
-> 是否有可追溯证据？
-> 是否值得人工联系或导出？
```

### 核心输入

```json
{
  "task_id": 123,
  "icp_content": {
    "required": ["工业阀门", "沙特和阿联酋"],
    "excluded": [],
    "preferred": [],
    "requirements": []
  },
  "search_context": {
    "items": []
  },
  "search_result_fixtures": []
}
```

### 建议新增数据模型

| 表 | 用途 | 状态 |
| --- | --- | --- |
| `sales_search_result` | 原始搜索结果，保存 title、url、snippet、source | 待真实 provider 后实现 |
| `sales_company_candidate` | 候选公司，按 domain 去重，保存公司名、官网、评分、审核状态 | 待审核链路确认后实现 |
| `sales_candidate_evidence` | 候选命中证据，保存来源 URL、命中条件、证据文本、证据类型 | 待审核链路确认后实现 |

### 建议新增接口

| 接口 | 用途 | 状态 |
| --- | --- | --- |
| `POST /sales/tasks/{task_id}/search/context/preview` | 从已就绪 ICP 生成搜索上下文，不回写 ICP | 已完成 |
| `POST /sales/tasks/{task_id}/search/run/preview` | 从固定搜索结果样本生成 Search Run Report，并保存到 `sales_search_run.report_json` | 已完成V1 |
| `POST /sales/tasks/{task_id}/evidence/preview` | 旧版兼容路径，返回同一份 Search Run Report | 已完成V1 |
| `GET /sales/search/jobs/{job_id}/candidates` | 查看候选客户列表 | 待完成 |
| `POST /sales/candidates/{candidate_id}/approve` | 人工确认候选客户 | 待完成 |
| `POST /sales/candidates/{candidate_id}/reject` | 人工排除候选客户 | 待完成 |

### 质量门槛和回退策略

| 关卡 | 通过条件 | 不通过时 |
| --- | --- | --- |
| ICP 准入关卡 | `canStart=true`；核心产品/服务/行业已进入 required；默认策略不污染 ICP | 要求用户补充，或停留在 ICP 阶段 |
| Search Context 质量关卡 | items 的 `requirement_id` 可追溯；`attribute_key` 来自配置或为 `null`；terms 不过度泛化 | 调整上下文提示词，或提示用户补充目标 |
| 搜索结果关卡 | 达到最小唯一 domain 数；结果不是大量招聘、新闻、平台页 | 换 query、换 provider、降低或调整约束 |
| 候选准入关卡 | 有公司名或官网 domain；能关联至少一个来源 URL | 丢弃或降级为待人工确认 |
| 证据评分关卡 | required 均有证据；excluded 无硬冲突；证据可追溯 | 不进入正式候选，记录排除原因 |

## 可落地性与最终效果评估

### 总体结论

该设计 **可以分阶段落地**，但最终效果不能靠固定流程本身保证。它的可行性来自三点：

1. ICP 阶段已经把自然语言收敛为稳定输入契约。
2. 搜索阶段被拆成可观测、可回退、可停止的状态机。
3. 每个候选客户必须绑定来源和证据，避免只给不可解释的 AI 分数。

它的主要不确定性不在代码 CRUD，而在外部数据源质量、搜索覆盖率、网页内容可抽取性、公司去重准确性和业务人员对候选的接受率。因此 V1 的目标应该是 **显著减少人工找客户和初筛时间**，不是承诺自动生成完全准确、可直接成交的客户名单。

### 第一性原理拆解

获客搜索的真实价值链路不是“跑完多少步骤”，而是：

```text
用户目标是否清楚
-> 是否能找到真实公司
-> 是否能证明公司匹配
-> 是否能排除明显不合适对象
-> 销售是否愿意联系
-> 是否能进入后续触达或 CRM
```

只要某一步不能产出价值，继续执行后面的步骤就是浪费。例如没有找到唯一公司官网，却继续做评分；没有证据来源，却把候选放入正式结果；搜索结果全是招聘和新闻，却继续抽取公司。这些都会造成“系统很忙，但业务无用”。

### 分层可落地性

| 层级 | 可落地性 | 原因 | 主要风险 |
| --- | --- | --- | --- |
| Search Context Preview | 高 | 不入库、实时生成，输出结构小且可验证 | 过度扩展会引入噪声，必须限制为等价或近等价表达 |
| Query 生成 | 中 | 应基于 Search Context 组合，不宜先做复杂规则 | 多语言、国家/区域、客户类型组合容易爆炸 |
| 搜索 Provider 接入 | 中 | 技术接入不难，但受 provider 配额、费用、排序质量影响 | 不同 provider 结果质量差异大，稳定性不可完全控制 |
| 原始结果入库 | 高 | title/url/snippet/source 是明确结构 | URL 规范化和重复结果需要处理 |
| 候选公司抽取 | 中 | domain 去重可先做，复杂公司名抽取可后置 | 官网、平台页、目录页、新闻页混杂，误抽风险高 |
| 证据校验与评分 | 中低到中 | 可先做基于来源片段和规则的粗评分，再引入 LLM 解释 | AI 评分容易看起来合理但不可验证，必须受证据约束 |
| 联系人/邮箱补全 | 中低 | 需要额外数据源或 enrichment provider | 成本、覆盖率、合规和准确率风险更高，不建议放入首个搜索 V1 |
| 自动触达 | 低到中 | 需要发信域名、退信、频控、合规、话术审核 | 过早自动触达会放大错误线索和品牌风险 |

### V1 应该交付的效果

V1 的合理目标是做成 **可解释的候选客户发现工具**：

| 目标 | 可承诺程度 | 说明 |
| --- | --- | --- |
| 从一段自然语言需求启动搜索 | 高 | ICP 阶段已支撑 |
| 自动生成有限数量、有预算边界的搜索 query | 高 | 规则模板即可落地 |
| 返回一批去重后的公司官网或公司候选 | 中 | 依赖搜索 provider 和网页质量 |
| 给每个候选展示匹配证据和来源 URL | 中高 | 只要证据不足就不进入正式候选 |
| 自动排除明显噪声结果 | 中高 | 招聘、新闻、薪资、平台页等可先规则过滤 |
| 给销售一个可审核、可导出的候选列表 | 高 | 前端和导出可控 |
| 自动判断客户一定精准、一定可成交 | 不可承诺 | 这不是搜索系统能保证的结果 |
| 自动完成联系人邮箱补全和触达 | 不建议作为 V1 承诺 | 需要额外数据源和合规控制 |

### 最终效果判断指标

系统是否有价值，不能只看“跑了多少任务”，必须看业务指标：

| 指标 | 含义 | 建议 V1 观察口径 |
| --- | --- | --- |
| 唯一 domain 数 | 搜索是否找到真实公司/官网 | 每个任务产出多少唯一公司域名 |
| 证据覆盖率 | 候选是否可解释 | 有来源 URL 和命中条件的候选占比 |
| 噪声率 | 结果是否被招聘、新闻、平台页污染 | 被过滤或人工排除的噪声占比 |
| 人工接受率 | 销售是否认为候选值得联系 | approve / reviewed |
| 单条有效线索成本 | 搜索 API、LLM、enrichment 的综合成本 | total_cost / approved_candidates |
| 单任务耗时 | 从启动到候选可审核的时间 | job_finished_at - job_started_at |
| 失败可解释率 | 失败时能否知道原因 | 失败 job 中有明确 error_code 的占比 |

V1 通过标准建议先定为：系统能稳定产出可审核候选，并能解释为什么某些任务失败或结果差。不要一开始就用成交率作为系统成败标准，因为成交受产品、价格、销售能力、市场时机、触达质量等因素影响。

### 主要失败模式

| 失败模式 | 表现 | 应对 |
| --- | --- | --- |
| Query 膨胀 | 一个 ICP 生成几十上百条 query，成本高但收益低 | 设置预算、优先级、最大组合数 |
| 搜索结果低质 | 大量招聘页、新闻页、目录页、无关平台页 | 噪声词、域名黑名单、结果关卡 |
| 候选不可解释 | 只有公司名和分数，没有来源 | 没有证据不进入正式候选 |
| AI 过度推断 | 把默认策略或模型猜测当成用户条件 | 默认策略只进执行计划，不回写 ICP |
| 去重不准 | 同一公司多个域名或多个页面重复出现 | 以 domain 为主，后续补充公司名归并 |
| 外部 provider 不稳定 | 配额、费用、结果质量波动 | provider 抽象、失败重试、可切换 |
| 用户约束过窄 | 搜不到足够结果 | 回到计划价值关卡，提示放宽条件 |
| 用户约束过宽 | 结果太多太杂 | 增加市场、客户类型、应用场景或预算限制 |

### MVP 收敛建议

为了验证真实价值，MVP 不应一开始做完整 AI SDR，而应收敛成：

```text
ICP 已就绪任务
-> 生成 5-10 条高优先级 query
-> 搜索并保存前若干页结果
-> 提取唯一 domain
-> 过滤明显噪声
-> 给出候选公司、来源 URL、命中证据、排除原因
-> 人工审核 approve/reject
```

暂不做：

- 自动发邮件
- 自动冷启动外呼
- 多轮自主 agent 决策
- 复杂联系人 enrichment waterfall
- CRM 深度同步

这些能力不是不能做，而是应该在候选公司质量被验证后再做。否则会把“不准的候选”直接放大到触达层，带来成本和品牌风险。

### 里程碑与验收口径

| 里程碑 | 范围 | 验收口径 |
| --- | --- | --- |
| M1 Search Context | 不入库，生成 `items[requirement_id/requirement_type/attribute_key/original/terms]` | 给定 ICP requirements 能生成搜索可用表达，且不污染 ICP |
| M2 离线证据链路 | 使用 fixture/fake provider 跑通结果、候选、证据和过程诊断 | 已完成V1；单测 20 条通过，Search Run Report fixture 100/100 通过 |
| M3 真实搜索 | 接入一个 provider，保存真实搜索结果 | 能稳定完成任务，并记录 provider 成本和失败原因 |
| M4 候选审核 | 前端展示候选、证据、排除原因，支持 approve/reject | 销售可以在页面判断候选是否值得联系 |
| M5 效果评估 | 用真实需求批量测试 | 统计人工接受率、噪声率、证据覆盖率、单条有效线索成本 |

### 最终判断

该设计的可落地性是 **工程上可落地，数据效果需要实验验证**。正确推进方式不是一次性做成全自动销售系统，而是先把“可解释候选客户发现”做扎实。

如果 M3/M4 后人工接受率低，说明问题可能不在流程，而在搜索源、query 策略、ICP 表达、行业数据可见性或候选准入门槛。此时应该优化前段搜索和证据，不应该贸然进入自动触达。

如果 M3/M4 后能稳定产出有证据、销售愿意审核的候选，下一步再考虑 enrichment、联系人补全、CRM 同步和半自动触达，才是合理的产品演进路径。

## 实现顺序建议

1. 已用 Search Context 和 fixture 固定输入，验证结果、候选、证据这些内部契约。
2. 下一步决定是否需要 query 组合层；如果需要，也应基于 Search Context 而不是直接拼 ICP。
3. 然后接真实搜索 provider，控制预算、超时、失败重试和 provider 切换。
4. 再把 Search Run Report 中的结果、证据和候选画像拆成可持久化结构，进入候选审核页。
5. 最后实现人工确认/排除、导出和效果评估。

这个顺序的关键原因是：搜索阶段的不确定性来自外部数据源，应该先把内部契约、状态机、质量门槛和证据结构固定下来，再接真实 provider。否则系统容易变成“流程跑完了，但销售不能用”的无效自动化。

## 新会话接手规则

后续每个阶段如果单独开新会话，应按以下规则推进：

1. 先阅读本文，并确认本次只处理哪个阶段，例如 S1、S2 或 S3。
2. 先复述该阶段的输入、输出、准入条件、完成标准。
3. 如果发现阶段边界不清楚，先更新本文，不要直接写代码。
4. 本阶段设计不能修改已完成阶段的核心契约，除非明确说明原因和兼容策略。
5. 本阶段可以新增更细设计文档，但必须回链本文，并保持本文的阶段状态同步。
6. 阶段完成后必须补充验收结果、剩余风险和下一阶段输入。

### 阶段设计文档模板

每个阶段的新文档建议使用以下结构：

```text
# Sx 阶段名称设计

## 阶段目标

## 不做什么

## 输入契约

## 输出契约

## 状态机

## 数据表设计

## API 设计

## 质量门槛

## 失败与回退

## 测试与验收

## 对下一阶段的交付物
```

### 下一次会话建议起点

如果下一次会话从 S3 开始，推荐目标是：

```text
设计 S3 Real Search Provider 阶段：
- 先确认 provider、预算、失败重试、超时和结果字段
- query 只能基于 Search Context 组合，不能回写 ICP
- 真实搜索结果先进入样本验证，不直接自动入正式候选
- 对比 Search Run Report 的 retrieved_results、quality_summary、diagnostics、candidate/uncertain/rejected 是否仍然合理
```
