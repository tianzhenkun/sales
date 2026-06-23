import re
from typing import Any
from urllib.parse import urlparse

from .constraint_schema import normalize_icp_content
from .search_context import normalize_search_context


def _text(value: Any) -> str:
    return str(value or "").strip()


def _clean_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _normalize_url(value: Any) -> str:
    text = _text(value)
    if not text:
        return ""
    if not re.match(r"^https?://", text, flags=re.IGNORECASE):
        text = f"https://{text}"
    parsed = urlparse(text)
    if not parsed.netloc:
        return ""
    return parsed.geturl()


def _domain_from_url(url: str) -> str:
    parsed = urlparse(url)
    domain = parsed.netloc.lower().split("@")[-1].split(":")[0]
    return domain.removeprefix("www.")


def _best_company_key(result: dict[str, Any]) -> tuple[str, str]:
    company_website = _normalize_url(
        result.get("company_website")
        or result.get("website")
    )
    company_domain = _text(result.get("company_domain") or result.get("domain")).lower()
    source_url = _normalize_url(result.get("url") or result.get("source_url"))

    if company_website:
        return _domain_from_url(company_website), company_website
    if company_domain:
        return company_domain.removeprefix("www."), f"https://{company_domain.removeprefix('www.')}"
    if source_url:
        return _domain_from_url(source_url), ""
    return "", ""


def normalize_search_results(value: Any) -> list[dict[str, Any]]:
    results, _ = _normalize_search_results_with_rejections(value)
    return results


def _normalize_search_results_with_rejections(value: Any) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    source = value.get("search_results") if isinstance(value, dict) else value
    raw_results = source if isinstance(source, list) else []
    results: list[dict[str, Any]] = []
    rejections: list[dict[str, Any]] = []
    seen: set[str] = set()

    for index, raw_item in enumerate(raw_results, start=1):
        if not isinstance(raw_item, dict):
            rejections.append({"input_index": index, "reason": "invalid_item"})
            continue
        source_url = _normalize_url(raw_item.get("url") or raw_item.get("source_url"))
        if not source_url:
            rejections.append({"input_index": index, "reason": "missing_source_url"})
            continue
        if source_url in seen:
            rejections.append({"input_index": index, "reason": "duplicate_source_url", "source_url": source_url})
            continue
        company_domain, company_website = _best_company_key(raw_item)
        if not company_domain:
            rejections.append({"input_index": index, "reason": "missing_company_domain", "source_url": source_url})
            continue
        seen.add(source_url)
        results.append(
            {
                "source_url": source_url,
                "source_domain": _domain_from_url(source_url),
                "company_domain": company_domain,
                "company_website": company_website,
                "company_name": _text(raw_item.get("company_name") or raw_item.get("name")),
                "title": _text(raw_item.get("title")),
                "snippet": _text(raw_item.get("snippet")),
                "page_text": _text(raw_item.get("page_text") or raw_item.get("content") or raw_item.get("body")),
            }
        )
    return results, rejections


def _source_text(result: dict[str, Any]) -> str:
    return _clean_space(" ".join([result["title"], result["snippet"], result["page_text"]]))


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？.!?])\s+|[\r\n]+|[;；]", text)
    return [_clean_space(part) for part in parts if _clean_space(part)]


def _contains_term(text: str, term: str) -> bool:
    clean_text = _clean_space(text).lower()
    clean_term = _clean_space(term).lower()
    if not clean_text or not clean_term:
        return False
    return clean_term in clean_text


def _find_evidence_text(result: dict[str, Any], terms: list[str]) -> str:
    text = _source_text(result)
    if not text:
        return ""
    for sentence in _sentences(text):
        if any(_contains_term(sentence, term) for term in terms):
            return sentence[:500]
    if any(_contains_term(text, term) for term in terms):
        return text[:500]
    return ""


def _requirements_by_id(icp_content: dict[str, Any]) -> dict[str, dict[str, Any]]:
    icp = normalize_icp_content(icp_content)
    return {
        item["id"]: item
        for item in icp["requirements"]
        if isinstance(item, dict) and _text(item.get("id"))
    }


def _context_items_by_requirement(search_context: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    context = normalize_search_context(search_context)
    by_requirement: dict[str, list[dict[str, Any]]] = {}
    for item in context["items"]:
        requirement_id = _text(item.get("requirement_id"))
        if not requirement_id:
            continue
        by_requirement.setdefault(requirement_id, []).append(item)
    return by_requirement


def _empty_coverage(requirements: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "requirement_id": requirement["id"],
            "requirement_text": requirement["text"],
            "status": "unknown",
            "evidence_ids": [],
        }
        for requirement in requirements.values()
    ]


def _coverage_index(coverage: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["requirement_id"]: item for item in coverage}


def _first_non_empty(values: list[str]) -> str | None:
    for value in values:
        if value:
            return value
    return None


def _candidate_reason(required_unknown: list[str], conflicts: list[dict[str, Any]]) -> dict[str, str]:
    if conflicts:
        names = "、".join(item["requirement_text"] for item in conflicts[:3])
        return {
            "status": "rejected",
            "reason": f"命中排除条件：{names}。",
        }
    if required_unknown:
        names = "、".join(required_unknown[:3])
        return {
            "status": "uncertain",
            "reason": f"缺少 required 需求证据：{names}。",
        }
    return {
        "status": "candidate",
        "reason": "required 需求均有证据支持，未发现排除冲突。",
    }


def _summarize(profiles: list[dict[str, Any]]) -> dict[str, Any]:
    summary = {"total_profiles": len(profiles), "candidate": 0, "uncertain": 0, "rejected": 0}
    for profile in profiles:
        status = profile["decision"]["status"]
        if status in summary:
            summary[status] += 1
    return summary


def build_company_evidence_profiles(
    *,
    icp_content: dict[str, Any],
    search_context: dict[str, Any],
    search_results: Any,
) -> dict[str, Any]:
    requirements = _requirements_by_id(icp_content)
    context_by_requirement = _context_items_by_requirement(search_context)
    results = normalize_search_results(search_results)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for result in results:
        grouped.setdefault(result["company_domain"], []).append(result)

    profiles: list[dict[str, Any]] = []
    for domain, group in sorted(grouped.items()):
        evidence: list[dict[str, Any]] = []
        conflicts: list[dict[str, Any]] = []
        coverage = _empty_coverage(requirements)
        coverage_by_id = _coverage_index(coverage)
        seen_evidence: set[tuple[str, str, str]] = set()

        for requirement_id, requirement in requirements.items():
            context_items = context_by_requirement.get(requirement_id, [])
            if not context_items:
                continue
            terms: list[str] = []
            for item in context_items:
                terms.extend(item["terms"])
                terms.append(item["original"])
            terms.append(requirement["text"])
            terms = list(dict.fromkeys(_text(term) for term in terms if _text(term)))

            for result in group:
                evidence_text = _find_evidence_text(result, terms)
                if not evidence_text:
                    continue
                dedupe_key = (requirement_id, result["source_url"], evidence_text)
                if dedupe_key in seen_evidence:
                    continue
                seen_evidence.add(dedupe_key)
                evidence_id = f"ev_{len(evidence) + 1:03d}"
                evidence.append(
                    {
                        "id": evidence_id,
                        "requirement_id": requirement_id,
                        "evidence_text": evidence_text,
                        "source_url": result["source_url"],
                    }
                )
                coverage_item = coverage_by_id[requirement_id]
                coverage_item["evidence_ids"].append(evidence_id)
                if requirement["type"] == "excluded":
                    coverage_item["status"] = "conflicted"
                    conflicts.append(
                        {
                            "requirement_id": requirement_id,
                            "requirement_text": requirement["text"],
                            "evidence_id": evidence_id,
                            "reason": "搜索结果文本命中用户排除条件。",
                        }
                    )
                elif coverage_item["status"] != "conflicted":
                    coverage_item["status"] = "supported"

        required_unknown = [
            item["requirement_text"]
            for item in coverage
            if requirements[item["requirement_id"]]["type"] == "required"
            and item["status"] != "supported"
        ]
        decision = _candidate_reason(required_unknown, conflicts)
        if decision["status"] == "rejected" or evidence:
            profiles.append(
                {
                    "company": {
                        "domain": domain,
                        "name": _first_non_empty([item["company_name"] for item in group]),
                        "website": _first_non_empty([item["company_website"] for item in group]),
                    },
                    "requirement_coverage": coverage,
                    "evidence": evidence,
                    "conflicts": conflicts,
                    "decision": decision,
                }
            )

    return {
        "status": "ready",
        "summary": _summarize(profiles),
        "profiles": profiles,
    }


def _count_by_key(items: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = _text(item.get(key)) or "unknown"
        counts[value] = counts.get(value, 0) + 1
    return counts


def _retrieved_result_items(
    results: list[dict[str, Any]],
    used_source_urls: set[str],
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for index, result in enumerate(results, start=1):
        used = result["source_url"] in used_source_urls
        items.append(
            {
                "result_id": f"r_{index:03d}",
                "source_url": result["source_url"],
                "source_domain": result["source_domain"],
                "title": result["title"],
                "snippet": result["snippet"],
                "company_domain": result["company_domain"],
                "company_website": result["company_website"] or None,
                "used_in_profile": used,
                "reject_reason": None if used else "no_requirement_evidence",
            }
        )
    return items


def _quality_summary(
    *,
    profiles: list[dict[str, Any]],
    results: list[dict[str, Any]],
    rejections: list[dict[str, Any]],
    retrieved_results: list[dict[str, Any]],
) -> dict[str, Any]:
    profile_summary = _summarize(profiles)
    conflicts = sum(len(profile["conflicts"]) for profile in profiles)
    return {
        "input_result_count": len(results) + len(rejections),
        "accepted_result_count": len(results),
        "rejected_input_count": len(rejections),
        "unique_domains": len({result["company_domain"] for result in results}),
        "used_result_count": sum(1 for result in retrieved_results if result["used_in_profile"]),
        "no_evidence_result_count": sum(1 for result in retrieved_results if not result["used_in_profile"]),
        "profile_count": profile_summary["total_profiles"],
        "candidate": profile_summary["candidate"],
        "uncertain": profile_summary["uncertain"],
        "rejected": profile_summary["rejected"],
        "excluded_conflicts": conflicts,
    }


def _diagnostics(
    *,
    quality: dict[str, Any],
    rejections: list[dict[str, Any]],
) -> dict[str, Any]:
    weak_steps: list[dict[str, str]] = []
    if quality["rejected_input_count"]:
        weak_steps.append(
            {
                "step": "input_normalization",
                "problem": "部分搜索结果缺少可追溯 URL 或重复，已被丢弃。",
                "suggestion": "检查搜索 provider 返回字段，确保每条结果有唯一 URL。",
            }
        )
    if quality["accepted_result_count"] and quality["used_result_count"] == 0:
        weak_steps.append(
            {
                "step": "candidate_evidence_profile",
                "problem": "搜索结果没有命中任何用户需求证据。",
                "suggestion": "优化 Search Context 扩词或 query 组合，必要时抓取网页正文。",
            }
        )
    elif quality["no_evidence_result_count"]:
        weak_steps.append(
            {
                "step": "candidate_evidence_profile",
                "problem": "部分结果没有可用证据，未进入公司画像判断。",
                "suggestion": "检查这些页面是否是目录页、新闻页、招聘页，或是否需要正文抓取。",
            }
        )
    if quality["excluded_conflicts"]:
        weak_steps.append(
            {
                "step": "candidate_evidence_profile",
                "problem": "部分候选命中用户排除条件。",
                "suggestion": "确认 excluded 扩词是否过宽；若命中准确，应保持排除。",
            }
        )
    return {
        "weak_steps": weak_steps,
        "rejected_input_reasons": _count_by_key(rejections, "reason"),
        "errors": [],
    }


def build_search_run_report(
    *,
    icp_content: dict[str, Any],
    search_context: dict[str, Any],
    search_results: Any,
    task_id: int | None = None,
    raw_prompt: str | None = None,
    run_id: str = "run_preview",
    mode: str = "fixture",
    pipeline_version: str = "s2.v1",
) -> dict[str, Any]:
    icp = normalize_icp_content(icp_content)
    context = normalize_search_context(search_context)
    results, rejections = _normalize_search_results_with_rejections(search_results)
    profile_result = build_company_evidence_profiles(
        icp_content=icp,
        search_context=context,
        search_results=search_results,
    )
    profiles = profile_result["profiles"]
    used_source_urls = {
        evidence["source_url"]
        for profile in profiles
        for evidence in profile["evidence"]
    }
    retrieved_results = _retrieved_result_items(results, used_source_urls)
    quality = _quality_summary(
        profiles=profiles,
        results=results,
        rejections=rejections,
        retrieved_results=retrieved_results,
    )
    return {
        "run": {
            "run_id": run_id,
            "task_id": task_id,
            "status": "completed",
            "mode": mode,
            "pipeline_version": pipeline_version,
        },
        "input_snapshot": {
            "raw_prompt": raw_prompt,
            "icp_content": icp,
            "search_context": context,
        },
        "steps": [
            {
                "step": "input_normalization",
                "status": "success",
                "input_result_count": quality["input_result_count"],
                "accepted_result_count": quality["accepted_result_count"],
                "rejected_input_count": quality["rejected_input_count"],
                "rejected_input_reasons": _count_by_key(rejections, "reason"),
            },
            {
                "step": "candidate_evidence_profile",
                "status": "success",
                "unique_domains": quality["unique_domains"],
                "used_result_count": quality["used_result_count"],
                "profile_count": quality["profile_count"],
                "decision_counts": {
                    "candidate": quality["candidate"],
                    "uncertain": quality["uncertain"],
                    "rejected": quality["rejected"],
                },
            },
        ],
        "retrieved_results": retrieved_results,
        "company_profiles": profiles,
        "quality_summary": quality,
        "diagnostics": _diagnostics(quality=quality, rejections=rejections),
    }
