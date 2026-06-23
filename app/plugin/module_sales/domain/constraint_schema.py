import json
from typing import Any

ATTRIBUTE_POLICIES = [
    {
        "key": "product_or_service",
        "name": "产品/服务/行业",
        "desc": "用户明确提到的产品、服务、品类、行业或业务方向；泛称如产品、客户、买家、海外客户不能算明确值。",
        "required": True,
        "fallback": False,
        "values": [],
    },
    {
        "key": "market_scope",
        "name": "目标市场",
        "desc": "用户明确提到的国家、地区、大洲、区域组或可作为地域范围的市场表达。",
        "required": False,
        "fallback": True,
        "values": [],
    },
    {
        "key": "customer_type",
        "name": "客户类型",
        "desc": "用户明确提到的公司类型、渠道对象或客户对象，例如进口商、分销商、批发商、制造商、品牌商、工程商、安装商等语义表达。",
        "required": False,
        "fallback": True,
        "values": [
            "进口商/贸易商",
            "分销商/批发商",
            "零售商/渠道商",
            "品牌商/制造商",
            "工程商/集成商/服务商",
            "终端企业/项目方",
        ],
    },
    {
        "key": "contact_role",
        "name": "联系人角色",
        "desc": "用户明确提到的岗位、部门、职责或决策角色。",
        "required": False,
        "fallback": True,
        "values": [
            "老板/高管",
            "采购/供应链负责人",
            "品类/产品负责人",
            "工程/项目负责人",
            "业务/渠道/电商负责人",
        ],
    },
]


def _startup_question(policy: dict[str, Any]) -> str:
    if policy["key"] == "product_or_service":
        return "请补充你要销售或提供的产品、服务、品类或业务方向。"
    return f"请补充{policy['name']}。"


def _startup_requirements() -> list[dict[str, str]]:
    return [
        {
            "key": policy["key"],
            "label": policy["name"],
            "question": _startup_question(policy),
        }
        for policy in ATTRIBUTE_POLICIES
        if policy["required"]
    ]


def _default_search_strategies() -> list[dict[str, Any]]:
    strategies: list[dict[str, Any]] = []
    for policy in ATTRIBUTE_POLICIES:
        if not policy["fallback"]:
            continue
        strategy = {
            "key": policy["key"],
            "label": policy["name"],
            "description": policy["desc"],
            "fallback": policy["fallback"],
            "default_values": list(policy["values"]),
            "stored_in_icp_content": False,
        }
        strategies.append(strategy)
    return strategies


STARTUP_REQUIREMENTS = _startup_requirements()
STARTUP_KEYS = {item["key"] for item in STARTUP_REQUIREMENTS}
STARTUP_BY_KEY = {item["key"]: item for item in STARTUP_REQUIREMENTS}
ICP_KEYS = ("required", "excluded", "preferred")
DEFAULT_SEARCH_STRATEGIES = _default_search_strategies()


def _text(value: Any) -> str:
    return str(value or "").strip()


def _normalize_item_texts(value: Any) -> list[str]:
    if value is None:
        return []
    values = value if isinstance(value, list) else [value]
    result: list[str] = []
    seen: set[str] = set()
    for item in values:
        if isinstance(item, dict):
            text = _text(item.get("text") or item.get("description") or item.get("value"))
        else:
            text = _text(item)
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def empty_icp_content() -> dict[str, Any]:
    return {**{key: [] for key in ICP_KEYS}, "requirements": []}


def attribute_policy_prompt() -> str:
    lines = [
        "基础属性配置：",
        "- 模型只根据 key/name/desc 从用户原文中做语义匹配。",
        "- values 不是用户条件示例，不能用于反推或补全用户没有说的内容。",
        "- fallback=true 只表示用户未提及时程序后续可以使用默认策略；默认值不要写进 icp。",
    ]
    for policy in ATTRIBUTE_POLICIES:
        values = "、".join(policy["values"]) if policy["values"] else "无"
        lines.extend(
            [
                f"- key: {policy['key']}",
                f"  name: {policy['name']}",
                f"  desc: {policy['desc']}",
                f"  required: {str(policy['required']).lower()}",
                f"  fallback: {str(policy['fallback']).lower()}",
                f"  values: {values}",
            ]
        )
    return "\n".join(lines)


def icp_policy_overview() -> dict[str, Any]:
    return {
        "finalIcpContentShape": empty_icp_content(),
        "attributePolicies": [dict(item) for item in ATTRIBUTE_POLICIES],
        "startupRequirements": [
            {
                "key": item["key"],
                "label": item["label"],
                "question": item["question"],
            }
            for item in STARTUP_REQUIREMENTS
        ],
        "defaultSearchStrategies": DEFAULT_SEARCH_STRATEGIES,
        "storageRule": "icp_content保存用户明确表达的required、excluded、preferred兼容视图，并生成统一requirements；默认搜索策略由ICP模块提供给搜索执行层，不写入icp_content。",
    }


def _normalize_attribute_key(value: Any) -> str | None:
    text = _text(value)
    allowed = {policy["key"] for policy in ATTRIBUTE_POLICIES}
    return text if text in allowed else None


def _normalize_requirement_type(value: Any) -> str:
    text = _text(value)
    if text.startswith("icp."):
        text = text.removeprefix("icp.")
    return text if text in ICP_KEYS else ""


def _normalize_requirement_items(source: dict[str, Any]) -> list[dict[str, Any]]:
    nested_icp = source.get("icp") if isinstance(source.get("icp"), dict) else {}
    raw_items: list[Any] = []
    for candidate in (source.get("requirements"), nested_icp.get("requirements")):
        if isinstance(candidate, list):
            raw_items.extend(candidate)

    items: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for raw_item in raw_items:
        if not isinstance(raw_item, dict):
            continue
        item_type = _normalize_requirement_type(raw_item.get("type") or raw_item.get("source"))
        text = _text(raw_item.get("text") or raw_item.get("description") or raw_item.get("value"))
        if not item_type or not text:
            continue
        dedupe_key = (item_type, text)
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        items.append(
            {
                "type": item_type,
                "text": text,
                "attribute_key": _normalize_attribute_key(raw_item.get("attribute_key") or raw_item.get("key")),
            }
        )
    return items


def _build_requirements(
    result: dict[str, Any],
    supplied_requirements: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    attribute_by_item = {
        (item["type"], item["text"]): item.get("attribute_key")
        for item in supplied_requirements
    }

    requirements: list[dict[str, Any]] = []
    counter = 1
    for item_type in ICP_KEYS:
        for text in result[item_type]:
            requirement = {
                "id": f"req_{counter:03d}",
                "type": item_type,
                "text": text,
                "attribute_key": attribute_by_item.get((item_type, text)),
            }
            requirements.append(requirement)
            counter += 1
    return requirements


def normalize_icp_content(value: Any) -> dict[str, Any]:
    source = value if isinstance(value, dict) else {}
    nested_icp = source.get("icp") if isinstance(source.get("icp"), dict) else {}
    result = empty_icp_content()
    supplied_requirements = _normalize_requirement_items(source)

    for key in ICP_KEYS:
        result[key].extend(_normalize_item_texts(source.get(key)))
        result[key].extend(_normalize_item_texts(nested_icp.get(key)))

    # 启动证据必须进入 required，否则后续搜索会丢掉最核心的产品/业务方向。
    for check in normalize_startup_checks(source):
        if check.get("passed") and check.get("evidence"):
            evidence = str(check["evidence"]).strip()
            result["required"].append(evidence)
            supplied_requirements.append(
                {
                    "type": "required",
                    "text": evidence,
                    "attribute_key": check.get("key"),
                }
            )

    for key in ICP_KEYS:
        deduped: list[str] = []
        seen: set[str] = set()
        for item in result[key]:
            if item in seen:
                continue
            seen.add(item)
            deduped.append(item)
        result[key] = deduped

    result["requirements"] = _build_requirements(result, supplied_requirements)
    return result


def normalize_icp_content_with_startup_checks(
    icp_content: Any,
    startup_checks: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    # continue 接口会分开接收 ICP 和启动项，这里统一归一化，避免核心产品证据丢失。
    return normalize_icp_content(
        {
            "icp": icp_content,
            "startupChecks": startup_checks or [],
        }
    )


def _normalize_startup_key(value: Any) -> str:
    text = _text(value)
    return text if text in STARTUP_KEYS else ""


def _raw_startup_checks(value: Any) -> list[Any]:
    source = value if isinstance(value, dict) else {}
    checks = source.get("startupChecks")
    return checks if isinstance(checks, list) else []


def normalize_startup_checks(value: Any) -> list[dict[str, Any]]:
    by_key: dict[str, dict[str, Any]] = {}
    for item in _raw_startup_checks(value):
        if not isinstance(item, dict):
            continue
        key = _normalize_startup_key(item.get("key"))
        if not key:
            continue
        evidence = _text(item.get("evidence"))
        requirement = STARTUP_BY_KEY[key]
        by_key[key] = {
            "key": key,
            "label": requirement["label"],
            "passed": bool(item.get("passed")) and bool(evidence),
            "evidence": evidence,
        }

    checks: list[dict[str, Any]] = []
    for requirement in STARTUP_REQUIREMENTS:
        checks.append(
            by_key.get(
                requirement["key"],
                {
                    "key": requirement["key"],
                    "label": requirement["label"],
                    "passed": False,
                    "evidence": "",
                },
            )
        )
    return checks


def build_startup_feedback(value: Any) -> dict[str, Any]:
    checks = normalize_startup_checks(value)
    missing = []
    for check in checks:
        if check["passed"]:
            continue
        requirement = STARTUP_BY_KEY[check["key"]]
        missing.append(
            {
                "code": requirement["key"],
                "label": requirement["label"],
                "question": requirement["question"],
            }
        )
    return {
        "canStart": not missing,
        "missing": missing,
        "startupChecks": checks,
    }


def normalize_startup_feedback(value: Any, *, default_can_start: bool = False) -> dict[str, Any]:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except Exception:
            value = {}
    if isinstance(value, dict) and "canStart" in value and "missing" in value:
        checks = normalize_startup_checks(value)
        missing = value.get("missing") if isinstance(value.get("missing"), list) else []
        clean_missing = []
        for item in missing:
            if isinstance(item, dict):
                code = _normalize_startup_key(item.get("code") or item.get("key"))
            else:
                code = _normalize_startup_key(item)
            if not code:
                continue
            requirement = STARTUP_BY_KEY[code]
            clean_missing.append(
                {
                    "code": code,
                    "label": requirement["label"],
                    "question": requirement["question"],
                }
            )
        return {
            "canStart": bool(value.get("canStart")) and not clean_missing,
            "missing": clean_missing,
            "startupChecks": checks,
        }
    if value:
        return build_startup_feedback(value)
    return {
        "canStart": default_can_start,
        "missing": [] if default_can_start else [
            {
                "code": item["key"],
                "label": item["label"],
                "question": item["question"],
            }
            for item in STARTUP_REQUIREMENTS
        ],
        "startupChecks": normalize_startup_checks({}),
    }
