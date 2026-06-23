from app.plugin.module_sales.domain.evidence_pipeline import (
    build_company_evidence_profiles,
    build_search_run_report,
    normalize_search_results,
)


def _icp() -> dict:
    return {
        "required": ["工业阀门", "沙特"],
        "excluded": [],
        "preferred": ["有沙特阿美供货案例"],
        "requirements": [
            {
                "id": "req_001",
                "type": "required",
                "text": "工业阀门",
                "attribute_key": "product_or_service",
            },
            {
                "id": "req_002",
                "type": "required",
                "text": "沙特",
                "attribute_key": "market_scope",
            },
            {
                "id": "req_003",
                "type": "preferred",
                "text": "有沙特阿美供货案例",
                "attribute_key": None,
            },
        ],
    }


def _context() -> dict:
    return {
        "items": [
            {
                "requirement_id": "req_001",
                "requirement_type": "required",
                "attribute_key": "product_or_service",
                "original": "工业阀门",
                "terms": ["industrial valves", "industrial valve"],
            },
            {
                "requirement_id": "req_002",
                "requirement_type": "required",
                "attribute_key": "market_scope",
                "original": "沙特",
                "terms": ["Saudi Arabia", "KSA"],
            },
            {
                "requirement_id": "req_003",
                "requirement_type": "preferred",
                "attribute_key": None,
                "original": "有沙特阿美供货案例",
                "terms": ["Saudi Aramco supplier", "Saudi Aramco vendor"],
            },
        ]
    }


def test_profile_accepts_company_with_many_products_when_target_product_is_supported() -> None:
    result = build_company_evidence_profiles(
        icp_content=_icp(),
        search_context=_context(),
        search_results=[
            {
                "url": "https://abcvalve.com/products",
                "company_name": "ABC Valve Trading",
                "snippet": (
                    "We supply pumps, pipes, industrial valves and fittings "
                    "for oil and gas projects in Saudi Arabia."
                ),
            }
        ],
    )

    assert result["summary"] == {"total_profiles": 1, "candidate": 1, "uncertain": 0, "rejected": 0}
    profile = result["profiles"][0]
    assert profile["company"] == {
        "domain": "abcvalve.com",
        "name": "ABC Valve Trading",
        "website": None,
    }
    coverage = {item["requirement_id"]: item["status"] for item in profile["requirement_coverage"]}
    assert coverage == {"req_001": "supported", "req_002": "supported", "req_003": "unknown"}
    assert profile["decision"]["status"] == "candidate"
    assert profile["evidence"][0]["source_url"] == "https://abcvalve.com/products"
    assert "industrial valves" in profile["evidence"][0]["evidence_text"]


def test_profile_rejects_when_excluded_requirement_is_supported_by_source_text() -> None:
    icp = {
        **_icp(),
        "excluded": ["维修服务商"],
        "requirements": [
            _icp()["requirements"][0],
            _icp()["requirements"][1],
            {
                "id": "req_003",
                "type": "excluded",
                "text": "维修服务商",
                "attribute_key": None,
            },
            {
                "id": "req_004",
                "type": "preferred",
                "text": "有沙特阿美供货案例",
                "attribute_key": None,
            },
        ],
    }
    context = {
        "items": [
            _context()["items"][0],
            _context()["items"][1],
            {
                "requirement_id": "req_003",
                "requirement_type": "excluded",
                "attribute_key": None,
                "original": "维修服务商",
                "terms": ["valve repair service", "valve maintenance"],
            },
            {
                "requirement_id": "req_004",
                "requirement_type": "preferred",
                "attribute_key": None,
                "original": "有沙特阿美供货案例",
                "terms": ["Saudi Aramco supplier", "Saudi Aramco vendor"],
            },
        ]
    }

    result = build_company_evidence_profiles(
        icp_content=icp,
        search_context=context,
        search_results=[
            {
                "url": "https://repairco.com/services",
                "company_name": "RepairCo",
                "snippet": (
                    "RepairCo supplies industrial valves in Saudi Arabia. "
                    "Our main business is valve repair service and maintenance."
                ),
            }
        ],
    )

    profile = result["profiles"][0]
    assert profile["decision"]["status"] == "rejected"
    assert profile["conflicts"] == [
        {
            "requirement_id": "req_003",
            "requirement_text": "维修服务商",
            "evidence_id": "ev_003",
            "reason": "搜索结果文本命中用户排除条件。",
        }
    ]
    coverage = {item["requirement_id"]: item["status"] for item in profile["requirement_coverage"]}
    assert coverage["req_003"] == "conflicted"


def test_profile_is_uncertain_when_required_evidence_is_missing() -> None:
    result = build_company_evidence_profiles(
        icp_content=_icp(),
        search_context=_context(),
        search_results=[
            {
                "url": "https://globalvalves.example/catalog",
                "snippet": "Global Valves supplies industrial valves and fittings for energy projects.",
            }
        ],
    )

    profile = result["profiles"][0]
    coverage = {item["requirement_id"]: item["status"] for item in profile["requirement_coverage"]}
    assert coverage["req_001"] == "supported"
    assert coverage["req_002"] == "unknown"
    assert profile["decision"]["status"] == "uncertain"
    assert "沙特" in profile["decision"]["reason"]


def test_profile_ignores_fallback_context_for_requirement_coverage() -> None:
    context = {
        "items": [
            {
                "requirement_id": None,
                "requirement_type": "fallback",
                "attribute_key": "customer_type",
                "original": "进口商/贸易商",
                "terms": ["importer", "trading company"],
            }
        ]
    }

    result = build_company_evidence_profiles(
        icp_content=_icp(),
        search_context=context,
        search_results=[
            {
                "url": "https://importer.example/about",
                "snippet": "We are a trading company and importer in Saudi Arabia.",
            }
        ],
    )

    assert result["summary"] == {"total_profiles": 0, "candidate": 0, "uncertain": 0, "rejected": 0}
    assert result["profiles"] == []


def test_search_result_normalization_requires_traceable_url_and_groups_by_company_website() -> None:
    results = normalize_search_results(
        [
            {"title": "No URL", "snippet": "industrial valves"},
            {
                "url": "directory.example/acme",
                "company_website": "https://acme-valves.example",
                "snippet": "ACME industrial valves",
            },
        ]
    )

    assert results == [
        {
            "source_url": "https://directory.example/acme",
            "source_domain": "directory.example",
            "company_domain": "acme-valves.example",
            "company_website": "https://acme-valves.example",
            "company_name": "",
            "title": "",
            "snippet": "ACME industrial valves",
            "page_text": "",
        }
    ]


def test_search_run_report_keeps_process_diagnostics_without_extra_profile_fields() -> None:
    report = build_search_run_report(
        icp_content=_icp(),
        search_context=_context(),
        search_results=[
            {
                "url": "https://abcvalve.com/products",
                "company_name": "ABC Valve Trading",
                "snippet": "ABC supplies industrial valves for customers in Saudi Arabia.",
            },
            {"title": "Missing URL", "snippet": "industrial valves in Saudi Arabia"},
            {
                "url": "https://abcvalve.com/products",
                "snippet": "Duplicate result should be rejected.",
            },
            {
                "url": "https://news.example/story",
                "title": "Company update",
                "snippet": "General company news with no relevant requirement evidence.",
                "page_text": "This long body should not be copied into retrieved_results.",
            },
        ],
        task_id=123,
        raw_prompt="找沙特工业阀门进口商",
        run_id="run_test",
    )

    assert report["run"] == {
        "run_id": "run_test",
        "task_id": 123,
        "status": "completed",
        "mode": "fixture",
        "pipeline_version": "s2.v1",
    }
    assert report["steps"][0] == {
        "step": "input_normalization",
        "status": "success",
        "input_result_count": 4,
        "accepted_result_count": 2,
        "rejected_input_count": 2,
        "rejected_input_reasons": {"missing_source_url": 1, "duplicate_source_url": 1},
    }
    assert report["quality_summary"]["used_result_count"] == 1
    assert report["quality_summary"]["no_evidence_result_count"] == 1
    assert report["quality_summary"]["candidate"] == 1
    assert len(report["company_profiles"]) == 1
    assert report["company_profiles"][0]["company"]["website"] is None
    assert report["retrieved_results"] == [
        {
            "result_id": "r_001",
            "source_url": "https://abcvalve.com/products",
            "source_domain": "abcvalve.com",
            "title": "",
            "snippet": "ABC supplies industrial valves for customers in Saudi Arabia.",
            "company_domain": "abcvalve.com",
            "company_website": None,
            "used_in_profile": True,
            "reject_reason": None,
        },
        {
            "result_id": "r_002",
            "source_url": "https://news.example/story",
            "source_domain": "news.example",
            "title": "Company update",
            "snippet": "General company news with no relevant requirement evidence.",
            "company_domain": "news.example",
            "company_website": None,
            "used_in_profile": False,
            "reject_reason": "no_requirement_evidence",
        },
    ]
    assert "page_text" not in report["retrieved_results"][1]
    assert report["diagnostics"]["rejected_input_reasons"] == {
        "missing_source_url": 1,
        "duplicate_source_url": 1,
    }
    assert {item["step"] for item in report["diagnostics"]["weak_steps"]} == {
        "input_normalization",
        "candidate_evidence_profile",
    }
