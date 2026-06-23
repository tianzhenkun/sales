from app.plugin.module_sales.domain.constraint_schema import (
    attribute_policy_prompt,
    build_startup_feedback,
    icp_policy_overview,
    normalize_icp_content,
    normalize_icp_content_with_startup_checks,
)


def test_final_icp_content_keeps_only_search_constraints() -> None:
    parsed = {
        "canStart": True,
        "missing": [],
        "startupChecks": [
            {"key": "product_or_service", "passed": True, "evidence": "儿童益智玩具"},
        ],
        "rawPrompt": "我们做儿童益智玩具，想找德国和法国的进口商、批发商",
        "icp": {
            "required": ["儿童益智玩具", "德国和法国", "进口商、批发商"],
            "excluded": ["维修店"],
            "preferred": ["有线下渠道"],
        },
    }

    content = normalize_icp_content(parsed)

    assert set(content) == {"required", "excluded", "preferred", "requirements"}
    assert content == {
        "required": ["儿童益智玩具", "德国和法国", "进口商、批发商"],
        "excluded": ["维修店"],
        "preferred": ["有线下渠道"],
        "requirements": [
            {
                "id": "req_001",
                "type": "required",
                "text": "儿童益智玩具",
                "attribute_key": "product_or_service",
            },
            {"id": "req_002", "type": "required", "text": "德国和法国", "attribute_key": None},
            {"id": "req_003", "type": "required", "text": "进口商、批发商", "attribute_key": None},
            {"id": "req_004", "type": "excluded", "text": "维修店", "attribute_key": None},
            {"id": "req_005", "type": "preferred", "text": "有线下渠道", "attribute_key": None},
        ],
    }


def test_startup_product_evidence_is_added_to_required() -> None:
    parsed = {
        "startupChecks": [
            {"key": "product_or_service", "passed": True, "evidence": "儿童益智玩具"},
        ],
        "icp": {
            "required": ["德国和法国的进口商、批发商"],
            "excluded": [],
            "preferred": [],
        },
    }

    content = normalize_icp_content(parsed)

    assert "儿童益智玩具" in content["required"]
    assert "德国和法国的进口商、批发商" in content["required"]


def test_startup_feedback_only_blocks_missing_product() -> None:
    feedback = build_startup_feedback(
        {
            "startupChecks": [
                {"key": "product_or_service", "passed": False, "evidence": ""},
                {"key": "market_scope", "passed": True, "evidence": "沙特"},
                {"key": "customer_type", "passed": True, "evidence": "进口商"},
            ]
        }
    )
    content = normalize_icp_content(
        {
            "required": ["工业阀门", "沙特"],
            "excluded": [],
            "preferred": [],
            **feedback,
        }
    )

    assert feedback["canStart"] is False
    assert [item["code"] for item in feedback["missing"]] == ["product_or_service"]
    assert set(content) == {"required", "excluded", "preferred", "requirements"}
    assert "missing" not in content
    assert "canStart" not in content
    assert "startupChecks" not in content


def test_policy_overview_lists_single_startup_item_and_default_strategies() -> None:
    policy = icp_policy_overview()

    assert [item["key"] for item in policy["startupRequirements"]] == ["product_or_service"]
    strategy_keys = {item["key"] for item in policy["defaultSearchStrategies"]}
    assert strategy_keys == {"market_scope", "customer_type", "contact_role"}
    assert policy["finalIcpContentShape"] == {"required": [], "excluded": [], "preferred": [], "requirements": []}


def test_attribute_policies_are_minimal_and_do_not_store_global_as_market_value() -> None:
    policy = icp_policy_overview()
    attributes = policy["attributePolicies"]

    assert [item["key"] for item in attributes] == [
        "product_or_service",
        "market_scope",
        "customer_type",
        "contact_role",
    ]
    assert all(set(item) == {"key", "name", "desc", "required", "fallback", "values"} for item in attributes)
    assert all("examples" not in item and "non_examples" not in item for item in attributes)

    by_key = {item["key"]: item for item in attributes}
    assert by_key["product_or_service"]["required"] is True
    assert by_key["product_or_service"]["fallback"] is False
    assert by_key["market_scope"]["required"] is False
    assert by_key["market_scope"]["fallback"] is True
    assert by_key["market_scope"]["values"] == []


def test_attribute_policy_prompt_uses_description_not_examples() -> None:
    prompt = attribute_policy_prompt()

    assert "desc:" in prompt
    assert "examples" not in prompt
    assert "non_examples" not in prompt
    assert "global" not in prompt


def test_continue_payload_merges_startup_evidence_into_required_server_side() -> None:
    content = normalize_icp_content_with_startup_checks(
        {
            "required": ["德国", "进口商"],
            "excluded": ["维修店"],
            "preferred": [],
        },
        [
            {
                "key": "product_or_service",
                "passed": True,
                "evidence": "儿童益智玩具",
            }
        ],
    )

    assert content == {
        "required": ["德国", "进口商", "儿童益智玩具"],
        "excluded": ["维修店"],
        "preferred": [],
        "requirements": [
            {"id": "req_001", "type": "required", "text": "德国", "attribute_key": None},
            {"id": "req_002", "type": "required", "text": "进口商", "attribute_key": None},
            {
                "id": "req_003",
                "type": "required",
                "text": "儿童益智玩具",
                "attribute_key": "product_or_service",
            },
            {"id": "req_004", "type": "excluded", "text": "维修店", "attribute_key": None},
        ],
    }


def test_requirements_preserve_model_attribute_keys_and_custom_points() -> None:
    content = normalize_icp_content(
        {
            "icp": {
                "required": ["工业阀门", "沙特", "有沙特阿美供货案例"],
                "excluded": [],
                "preferred": [],
                "requirements": [
                    {"type": "required", "text": "工业阀门", "attribute_key": "product_or_service"},
                    {"type": "required", "text": "沙特", "attribute_key": "market_scope"},
                    {"type": "required", "text": "有沙特阿美供货案例", "attribute_key": None},
                ],
            }
        }
    )

    assert content["requirements"] == [
        {"id": "req_001", "type": "required", "text": "工业阀门", "attribute_key": "product_or_service"},
        {"id": "req_002", "type": "required", "text": "沙特", "attribute_key": "market_scope"},
        {"id": "req_003", "type": "required", "text": "有沙特阿美供货案例", "attribute_key": None},
    ]
