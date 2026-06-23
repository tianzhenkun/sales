# ICP 模块设计说明

## 模块职责

ICP 模块负责把用户自然语言需求转成后续获客搜索可使用的输入。它只把用户明确表达的条件保存到 `icp_content`，并生成统一 `requirements` 供扩词、证据和公司画像引用，同时在模块内部维护默认搜索策略，供后续搜索执行层使用。

当前实现不再维护旧版 `sales_icp_category`、`sales_icp_field`、`sales_icp_template` 配置表，也不再提供字段配置或模板保存接口。ICP 的业务边界固定为：自然语言解析、启动校验反馈、最终搜索约束输出。

语义判断由大模型完成，代码只做结构守门：JSON 解析、字段隔离、空值清理、去重、启动反馈生成。生产链路不使用规则 fallback 冒充成功解析；模型调用失败时应暴露失败，等待重试或让用户重新发起。

## 处理流程

```mermaid
flowchart TD
    A["用户输入自然语言需求"] --> B["前端调用 POST /sales/tasks/parse"]

    B --> C["后端 create_task_from_prompt"]
    C --> D["调用 DeepSeek 解析"]

    D -->|成功| E["模型输出 JSON"]
    D -->|失败| X["直接返回解析失败，不使用规则 fallback 冒充成功"]

    E --> F["结构守门 normalize_icp_content"]
    F --> G["生成 icp_content<br/>三类数组兼容视图 + requirements"]
    G --> G1["required / excluded / preferred"]
    G --> G2["requirements"]

    E --> H["生成 startup_feedback"]
    H --> H1["canStart"]
    H --> H2["missing"]
    H --> H3["startupChecks"]

    G --> I["写入 sales_task_icp.icp_content"]
    H --> J["写入 sales_task.startup_feedback"]
    A --> K["原始需求写入 sales_task.raw_prompt"]

    I --> L["返回任务结果给前端"]
    J --> L
    K --> L

    L --> M{canStart?}

    M -->|true| N["可以进入后续搜索阶段"]
    M -->|false| O["前端提示用户补充缺失启动项"]

    O --> P["用户补充产品/服务/行业"]
    P --> Q["调用 POST /sales/tasks/{task_id}/continue"]
    Q --> R["重新校验 startupChecks 并更新 icp_content"]
    R --> M
```

## 职责边界

```mermaid
flowchart LR
    A["用户自然语言"] --> B["大模型负责语义理解"]

    B --> C["判断哪些是明确条件"]
    B --> D["判断哪些可执行、可验证"]
    B --> E["判断哪些是启动必需信息"]

    C --> F["required / excluded / preferred + requirements"]
    D --> F
    E --> G["startupChecks"]

    F --> H["sales_task_icp.icp_content"]
    G --> I["sales_task.startup_feedback"]

    J["代码"] --> K["只做结构守门"]
    K --> K1["JSON解析"]
    K --> K2["字段隔离"]
    K --> K3["去空值/去重"]
    K --> K4["生成 canStart/missing"]

    J -.不做.-> L["语义枚举兜底"]
    J -.不做.-> M["自动补国家/客户类型"]
    J -.不做.-> N["规则 fallback 冒充成功"]
```

## 最终存储结构

`sales_task_icp.icp_content` 保存用户明确条件。`required`、`excluded`、`preferred` 继续作为兼容视图；`requirements` 是后续 Search Context、Evidence 和 Company Profile 的主引用结构。

```json
{
  "required": [],
  "excluded": [],
  "preferred": [],
  "requirements": [
    {
      "id": "req_001",
      "type": "required",
      "text": "用户原文需求点",
      "attribute_key": "能匹配基础属性配置时填key，否则为null"
    }
  ]
}
```

- `required`：用户明确要求必须满足，或普通陈述的查询目标。
- `excluded`：用户明确说不要、不找、排除的内容。
- `preferred`：用户明确说最好、优先、希望满足的内容。
- `requirements`：统一需求点，每条需求都有稳定 `id`；临时需求点也保留，`attribute_key` 可以为 `null`。

以下内容不进入 `icp_content`：

- `canStart`
- `missing`
- `startupChecks`
- `rawPrompt`
- 系统默认客户类型
- 系统默认联系人角色
- 系统默认市场策略

原始需求存放在 `sales_task.raw_prompt`。启动校验反馈存放在 `sales_task.startup_feedback`，只用于调用方补充缺失信息和任务状态控制。

当前核心表只有：

| 表 | 职责 |
| --- | --- |
| `sales_task` | 保存原始需求、任务状态、启动校验反馈 |
| `sales_task_icp` | 保存后续搜索可使用的 `icp_content` |

## 启动项

启动项是“缺了就不能合理启动搜索”的最低信息，不等同于搜索会使用的全部属性。

| 启动项 | 是否必填 | 默认值 | 缺失处理 |
| --- | --- | --- | --- |
| 产品/服务/行业/业务方向 | 是 | 无 | 返回 `canStart=false`，要求用户补充 |

只有 `product_or_service` 是硬启动项：

```json
{
  "key": "product_or_service",
  "label": "产品/服务/行业",
  "question": "请补充你要销售或提供的产品、服务、品类或业务方向。"
}
```

目标市场、客户类型、联系人角色都不是启动必填项。用户没说时不阻断任务，由默认搜索策略处理。

## 接口边界

| 接口 | 职责 |
| --- | --- |
| `GET /sales/icp/policy` | 返回基础属性配置、启动项和默认策略说明 |
| `POST /sales/tasks/parse` | 解析用户自然语言需求，创建任务和 ICP |
| `GET /sales/tasks/{task_id}` | 读取任务、ICP 和启动校验反馈 |
| `POST /sales/tasks/{task_id}/continue` | 用户补充启动项后重新校验并更新 ICP |
| `POST /sales/tasks/{task_id}/search/context/preview` | 基于已就绪 ICP 实时生成 Search Context，不入库、不回写 ICP |

## 基础属性策略

ICP 模块维护一组轻量基础属性配置，只覆盖通用、基础、需要特殊处理的属性。它不是完整字段表，也不要求把用户所有需求都结构化。

当前配置字段为：

```json
{
  "key": "唯一标识",
  "name": "中文名称",
  "desc": "给模型做语义匹配的说明",
  "required": false,
  "fallback": false,
  "values": []
}
```

当前基础属性：

| key | 名称 | required | fallback | values |
| --- | --- | --- | --- | --- |
| `product_or_service` | 产品/服务/行业 | 是 | 否 | `[]` |
| `market_scope` | 目标市场 | 否 | 是 | `[]` |
| `customer_type` | 客户类型 | 否 | 是 | 默认 B2B 客户类型 |
| `contact_role` | 联系人角色 | 否 | 是 | 默认联系人角色 |

`desc` 用于大模型理解属性边界；`values` 只在用户没说且 `fallback=true` 时给后续阶段使用，不能反向写入 `icp_content`。

默认策略属于 ICP 模块能力，但不属于 `icp_content` 存储内容。用户明确说出的基础属性仍按语义进入 `required`、`excluded` 或 `preferred`；用户没说时，只由后续阶段按配置决定是否使用默认值。

默认客户类型：

```json
[
  "进口商/贸易商",
  "分销商/批发商",
  "零售商/渠道商",
  "品牌商/制造商",
  "工程商/集成商/服务商",
  "终端企业/项目方"
]
```

默认联系人角色：

```json
[
  "老板/高管",
  "采购/供应链负责人",
  "品类/产品负责人",
  "工程/项目负责人",
  "业务/渠道/电商负责人"
]
```

## 示例

用户输入：

```text
我们做工业阀门，目标沙特和阿联酋。
```

最终 `icp_content`：

```json
{
  "required": ["工业阀门", "沙特和阿联酋"],
  "excluded": [],
  "preferred": [],
  "requirements": [
    {"id": "req_001", "type": "required", "text": "工业阀门", "attribute_key": "product_or_service"},
    {"id": "req_002", "type": "required", "text": "沙特和阿联酋", "attribute_key": "market_scope"}
  ]
}
```

这条需求可以启动，因为用户已经明确了产品/行业。用户没有说客户类型，不写入 ICP，搜索执行时默认覆盖相关 B2B 客户类型。

用户输入：

```text
帮我找德国和法国的进口商、分销商。
```

启动反馈：

```json
{
  "canStart": false,
  "missing": [
    {
      "code": "product_or_service",
      "label": "产品/服务/行业",
      "question": "请补充你要销售或提供的产品、服务、品类或业务方向。"
    }
  ]
}
```

这条需求不能启动，因为没有产品、服务、品类或业务方向。

## Search Context Preview

Search Context Preview 是 ICP 之后、真实搜索之前的搜索前置语义准备。它只实时返回后续搜索可用表达，不保存到数据库。

输出结构保持通用，不按当前属性写死顶层字段：

```json
{
  "items": [
    {
      "requirement_id": "req_001",
      "requirement_type": "required",
      "attribute_key": "product_or_service",
      "original": "工业阀门",
      "terms": ["工业阀门", "industrial valve", "industrial valves"]
    }
  ]
}
```

约束：

- `requirement_id` 指向 `icp_content.requirements`；fallback 项为 `null`。
- `attribute_key` 来自 requirement 或 fallback 配置；临时需求点可以为 `null`。
- `requirement_type` 必须是 `required`、`excluded`、`preferred` 或 `fallback`。
- `terms` 只保留能直接用于搜索的字符串，不输出 `type`、`lang`、`confidence` 等暂时不用的字段。
- `fallback` 表示系统默认策略，不代表用户明确要求。
- `fallback` 的 `terms` 也要转成英文或海外搜索常用表达；如果只能原样返回中文，搜索价值不足，应视为需要优化的结果。
- Search Context 不能写回 `sales_task_icp.icp_content`。
