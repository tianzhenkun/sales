# 搜索运行报告 V1 设计

## 定位

搜索运行报告不是完整公司档案，而是一次获客搜索过程的可复盘 JSON。它要回答：

```text
这次任务输入是什么？
系统处理了哪些搜索结果？
哪些页面被用于候选画像？
哪些页面被丢弃，为什么？
最终留下、待确认、排除哪些公司？
下一步应该优化哪一段？
```

公司画像只是 `company_profiles` 的子结构。V1 不追求填满公司信息，不抽联系人、邮箱、营收、规模、成立时间，也不承诺网页内容真实。它只保证每个进入判断的结论都能回到来源 URL 和原文证据。

新脚手架迁移后，Search Run Report 会作为整体 JSON 保存到 `sales_search_run.report_json`。当前仍不拆 `sales_search_result`、`sales_company_candidate`、`sales_candidate_evidence` 明细表，避免在真实搜索 provider 和审核链路稳定前过早结构化。

## 输出结构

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
  "steps": [],
  "retrieved_results": [],
  "company_profiles": [],
  "quality_summary": {},
  "diagnostics": {}
}
```

## 顶层字段

| 字段 | 含义 | 是否必要 |
| --- | --- | --- |
| `run` | 本次运行的身份、状态、模式、版本 | 必要 |
| `input_snapshot` | 本次运行使用的输入快照 | 必要 |
| `steps` | 关键步骤的执行摘要 | 必要 |
| `retrieved_results` | 本次处理过的搜索结果页面 | 必要 |
| `company_profiles` | 候选公司证据画像 | 必要 |
| `quality_summary` | 质量统计，帮助快速判断效果 | 必要 |
| `diagnostics` | 弱点诊断和错误信息 | 必要 |

## steps

V1 只记录两个真实发生的步骤：

| step | 作用 |
| --- | --- |
| `input_normalization` | 归一化搜索结果，丢弃无 URL、重复 URL 或无法识别 domain 的输入 |
| `candidate_evidence_profile` | 从搜索结果中提取 evidence，生成候选公司画像和准入状态 |

暂不记录成本、耗时、provider 请求参数，因为 V1 还没有真实搜索 provider。这些字段等 S3 接入真实搜索后再补。

## retrieved_results

```json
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
```

| 字段 | 含义 |
| --- | --- |
| `result_id` | 本次运行内的搜索结果 ID |
| `source_url` | 来源 URL，没有 URL 的输入不进入 retrieved_results |
| `source_domain` | 来源域名 |
| `title` | 搜索结果标题 |
| `snippet` | 搜索结果摘要 |
| `company_domain` | 用于候选去重的 domain |
| `company_website` | 只有输入明确提供官网或公司 domain 时才填 |
| `used_in_profile` | 这条结果是否贡献了 evidence |
| `reject_reason` | 未贡献 evidence 时的原因 |

V1 不在 `retrieved_results` 里输出完整 `page_text`，避免报告过大；正文只作为 evidence 抽取输入。

## company_profiles

```json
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
```

| 字段 | 含义 |
| --- | --- |
| `company.domain` | V1 候选去重键 |
| `company.name` | 可选公司名，拿不到就是 `null` |
| `company.website` | 可选官网，不凭来源 URL 猜 |
| `requirement_coverage` | 每条 ICP requirement 的证据覆盖状态 |
| `evidence` | 原文证据库，必须有 `source_url` 和 `evidence_text` |
| `conflicts` | 命中 `excluded` 的硬冲突 |
| `decision` | 当前画像准入结论 |

`decision.status`：

| 状态 | 规则 |
| --- | --- |
| `candidate` | 所有 `required` 都有证据，且没有 `excluded` 冲突 |
| `uncertain` | 有部分证据，但至少一个 `required` 缺证据 |
| `rejected` | 命中 `excluded` 硬冲突 |

## quality_summary

| 字段 | 含义 |
| --- | --- |
| `input_result_count` | 输入搜索结果数量 |
| `accepted_result_count` | 通过归一化的结果数量 |
| `rejected_input_count` | 归一化阶段丢弃数量 |
| `unique_domains` | 唯一公司 domain 数 |
| `used_result_count` | 贡献 evidence 的结果数量 |
| `no_evidence_result_count` | 没有贡献 evidence 的结果数量 |
| `profile_count` | 生成公司画像数量 |
| `candidate` | 可进入候选数量 |
| `uncertain` | 证据不足数量 |
| `rejected` | 排除数量 |
| `excluded_conflicts` | 命中排除条件数量 |

## diagnostics

`diagnostics` 用于告诉后续优化应该看哪里。

```json
{
  "weak_steps": [
    {
      "step": "candidate_evidence_profile",
      "problem": "部分结果没有可用证据，未进入公司画像判断。",
      "suggestion": "检查这些页面是否是目录页、新闻页、招聘页，或是否需要正文抓取。"
    }
  ],
  "rejected_input_reasons": {
    "missing_source_url": 1
  },
  "errors": []
}
```

## 多产品公司规则

公司有 A、B、C 多个产品服务时，如果用户要找 B，只要搜索结果原文能证明该公司提供 B，并且没有命中用户排除条件，就可以进入候选。

系统不要求公司只做 B，也不会因为看到 A/C 就排除。只有当用户明确排除 A/C，或者 A/C 代表排除条件时，才会进入 `conflicts`。

## 不做什么

- 不生成完整公司百科。
- 不填无法从结果中获取的字段。
- 不把 fallback 默认策略写进 `requirement_coverage`。
- 不使用无 URL 的证据。
- 不把 `unknown` 包装成 `supported`。
- 不输出未使用的 `confidence`。
- 不记录真实搜索 provider 成本和耗时，等 S3 接入后再补。
- 不做真实搜索 provider、query 成本统计和审核导出。
- 不把候选公司和证据拆成正式业务明细表。

## 验证

当前 V1 验证包括：

- 单元测试：覆盖过程追踪、多产品正例、排除冲突、缺证据降级、fallback 忽略、URL 准入。
- 运行报告验证脚本：`python scripts/run_search_run_report_validation.py`
- 规模：20 个任务，100 条 fixture 搜索结果。
- 当前结果：100/100 passed。
