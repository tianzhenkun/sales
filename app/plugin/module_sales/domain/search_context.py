import json
from typing import Any

from .constraint_schema import ATTRIBUTE_POLICIES, ICP_KEYS, normalize_icp_content
from .llm_client import call_sales_llm_json

REQUIREMENT_TYPES = {*ICP_KEYS, "fallback"}
BROAD_EXCLUDED_TERMS = {
    "service",
    "services",
    "company",
    "companies",
    "supplier",
    "suppliers",
    "provider",
    "providers",
}


def _text(value: Any) -> str:
    return str(value or "").strip()


def _unique_texts(values: Any) -> list[str]:
    items = values if isinstance(values, list) else [values]
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        text = _text(item)
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def _safe_terms(terms: list[str], source: str) -> list[str]:
    if source != "icp.excluded":
        return terms
    return [term for term in terms if term.lower() not in BROAD_EXCLUDED_TERMS]


def _policy_by_key() -> dict[str, dict[str, Any]]:
    return {item["key"]: item for item in ATTRIBUTE_POLICIES}


def _normalize_attribute_key(value: Any) -> str | None:
    text = _text(value)
    return text if text in _policy_by_key() else None


def _requirement_type_from_source(value: Any) -> str:
    text = _text(value)
    if text == "fallback":
        return "fallback"
    if text.startswith("icp."):
        text = text.removeprefix("icp.")
    return text if text in REQUIREMENT_TYPES else ""


def _fallback_items() -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for policy in ATTRIBUTE_POLICIES:
        if not policy["fallback"]:
            continue
        for value in policy["values"]:
            result.append(
                {
                    "requirement_id": None,
                    "requirement_type": "fallback",
                    "attribute_key": policy["key"],
                    "original": value,
                    "terms": [value],
                }
            )
    return result


def normalize_search_context(value: Any) -> dict[str, Any]:
    source = value if isinstance(value, dict) else {}
    items: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()

    for raw_item in source.get("items", []):
        if not isinstance(raw_item, dict):
            continue
        requirement_id = _text(raw_item.get("requirement_id"))
        requirement_type = _requirement_type_from_source(raw_item.get("requirement_type") or raw_item.get("source"))
        raw_attribute_key = _text(raw_item.get("attribute_key") or raw_item.get("key"))
        attribute_key = _normalize_attribute_key(raw_attribute_key)
        original = _text(raw_item.get("original"))
        terms = _safe_terms(_unique_texts(raw_item.get("terms")), f"icp.{requirement_type}")
        if requirement_type not in REQUIREMENT_TYPES or not original or not terms:
            continue
        if raw_attribute_key and not attribute_key:
            continue
        if requirement_type == "fallback" and not attribute_key:
            continue
        dedupe_key = (requirement_id, requirement_type, attribute_key or "", original)
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        items.append(
            {
                "requirement_id": requirement_id or None,
                "requirement_type": requirement_type,
                "attribute_key": attribute_key,
                "original": original,
                "terms": terms,
            }
        )

    return {"items": items}


def search_context_prompt(icp_content: dict[str, Any]) -> str:
    policies = json.dumps(ATTRIBUTE_POLICIES, ensure_ascii=False, indent=2)
    icp = json.dumps(normalize_icp_content(icp_content), ensure_ascii=False, indent=2)
    fallback_items = json.dumps(_fallback_items(), ensure_ascii=False, indent=2)
    return f"""
你是一个B2B出海获客搜索上下文准备助手。请基于 ICP JSON 中的 requirements 和基础属性配置，生成后续搜索可直接使用的 search_context JSON。
只能输出 JSON，不要输出解释文字。

目标：
1. 把 ICP requirements 中用户明确表达的条件，转换成更适合搜索的多语言/常用表达。
2. 把 fallback 项转换成搜索可用表达，但必须标记 requirement_type=fallback。
3. 只输出能直接帮助后续搜索的字段。
4. 不改变 ICP，不把派生词、翻译、默认值写回 ICP。

基础属性配置：
{policies}

ICP JSON：
{icp}

可用 fallback 项：
{fallback_items}

输出结构必须是：
{{
  "items": [
    {{
      "requirement_id": "来自 ICP requirements 的 id；fallback 项为 null",
      "requirement_type": "required | excluded | preferred | fallback",
      "attribute_key": "来自 ICP requirement.attribute_key 或 fallback 配置 key；可以为 null",
      "original": "用户原文片段或 fallback 原值",
      "terms": ["可直接用于搜索的表达，必须包含 original 或与 original 等价/近等价的常用表达"]
    }}
  ]
}}

规则：
1. 对用户需求点，requirement_id、requirement_type、attribute_key、original 必须来自 ICP requirements，不要创造新的用户需求点。
2. attribute_key 可以为 null；这表示用户需求点匹配不到基础属性配置，但仍然必须按 original 生成搜索可用表达。
3. terms 只放字符串，不要输出 type、lang、confidence、reason。
4. 对产品/服务/行业，优先给出英文常用说法、常见短写法和必要的单复数变体；不要只输出过窄长词，也不要扩成更宽泛行业。
5. 对市场，给出英文标准名和高频别名；不要把未指定市场补成具体国家。
6. 对客户类型，用户明确说了就按用户表达扩展，必须包含直译、常见近义词和必要的单复数；用户没说时可以使用 fallback 项，但 fallback 的 terms 也必须转成英文或海外搜索常用表达，不要只原样返回中文。
7. 对联系人角色，只有表达能直接用于找联系人或公司页面时才输出高价值常用英文表达；不要为了凑数输出低价值岗位。
8. 对 requirement_type=excluded，生成负向搜索可用表达；负向词必须精确，不要输出 service、company、supplier、provider 这类会误伤正例的宽泛词。
9. preferred 可以生成搜索上下文，但不能当成硬性 required。
10. 去重；每个 original 的 terms 控制在 2-6 个高价值表达，只有非常明确的单一专名才可以少于 2 个。
11. fallback 项不是用户需求，requirement_id 必须为 null，requirement_type 必须为 fallback，attribute_key 必须来自 fallback 配置项。
"""


def build_search_context_with_deepseek(icp_content: dict[str, Any]) -> dict[str, Any]:
    try:
        parsed = call_sales_llm_json(
            [
                {"role": "system", "content": search_context_prompt(icp_content)},
            ]
        )
    except Exception as exc:
        raise RuntimeError(f"DeepSeek search context failed: {exc}") from exc

    return normalize_search_context(parsed)
