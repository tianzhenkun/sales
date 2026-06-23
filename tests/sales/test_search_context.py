from app.plugin.module_sales.domain.search_context import (
    normalize_search_context,
    search_context_prompt,
)


def test_normalize_search_context_keeps_minimal_search_fields() -> None:
    context = normalize_search_context(
        {
            "items": [
                {
                    "requirement_id": "req_001",
                    "requirement_type": "required",
                    "attribute_key": "product_or_service",
                    "original": "工业阀门",
                    "terms": ["工业阀门", "industrial valve", "industrial valve"],
                    "type": "translation",
                    "confidence": "high",
                },
                {
                    "requirement_id": "req_002",
                    "requirement_type": "required",
                    "attribute_key": "unknown_key",
                    "original": "乱造属性",
                    "terms": ["bad"],
                },
            ]
        }
    )

    assert context == {
        "items": [
            {
                "requirement_id": "req_001",
                "requirement_type": "required",
                "attribute_key": "product_or_service",
                "original": "工业阀门",
                "terms": ["工业阀门", "industrial valve"],
            }
        ]
    }


def test_normalize_search_context_allows_fallback_but_rejects_bad_source() -> None:
    context = normalize_search_context(
        {
            "items": [
                {
                    "requirement_id": None,
                    "requirement_type": "fallback",
                    "attribute_key": "customer_type",
                    "original": "进口商/贸易商",
                    "terms": ["importer", "trading company"],
                },
                {
                    "requirement_id": None,
                    "requirement_type": "model_guess",
                    "attribute_key": "customer_type",
                    "original": "采购商",
                    "terms": ["buyer"],
                },
            ]
        }
    )

    assert context["items"] == [
        {
            "requirement_id": None,
            "requirement_type": "fallback",
            "attribute_key": "customer_type",
            "original": "进口商/贸易商",
            "terms": ["importer", "trading company"],
        }
    ]


def test_normalize_search_context_filters_overbroad_excluded_terms() -> None:
    context = normalize_search_context(
        {
            "items": [
                {
                    "requirement_id": "req_001",
                    "requirement_type": "excluded",
                    "attribute_key": "product_or_service",
                    "original": "维修",
                    "terms": ["repair", "maintenance", "service", "provider"],
                }
            ]
        }
    )

    assert context["items"] == [
        {
            "requirement_id": "req_001",
            "requirement_type": "excluded",
            "attribute_key": "product_or_service",
            "original": "维修",
            "terms": ["repair", "maintenance"],
        }
    ]


def test_normalize_search_context_allows_custom_requirements_without_attribute_key() -> None:
    context = normalize_search_context(
        {
            "items": [
                {
                    "requirement_id": "req_003",
                    "requirement_type": "preferred",
                    "attribute_key": None,
                    "original": "有沙特阿美供货案例",
                    "terms": ["Saudi Aramco project reference", "Saudi Aramco supplier"],
                }
            ]
        }
    )

    assert context["items"] == [
        {
            "requirement_id": "req_003",
            "requirement_type": "preferred",
            "attribute_key": None,
            "original": "有沙特阿美供货案例",
            "terms": ["Saudi Aramco project reference", "Saudi Aramco supplier"],
        }
    ]


def test_search_context_prompt_uses_generic_items_not_fixed_term_buckets() -> None:
    prompt = search_context_prompt({"required": ["工业阀门", "沙特"], "excluded": [], "preferred": []})

    assert '"items"' in prompt
    assert "requirement_id" in prompt
    assert "attribute_key 可以为 null" in prompt
    assert "core_terms" not in prompt
    assert "market_terms" not in prompt
    assert "buyer_terms" not in prompt
    assert "不要输出 type、lang、confidence、reason" in prompt
    assert "fallback 的 terms 也必须转成英文或海外搜索常用表达" in prompt
    assert "不要只输出过窄长词" in prompt
    assert "不要输出 service、company、supplier、provider" in prompt
