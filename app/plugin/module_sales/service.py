import asyncio
import json
from datetime import datetime
from typing import Any

from app.api.v1.system.auth.schema import AuthSchema
from app.core.exceptions import CustomException
from app.utils.id_util import generate_snowflake_id

from .crud import SalesSearchRunCRUD, SalesTaskCRUD
from .domain.constraint_schema import (
    build_startup_feedback,
    icp_policy_overview,
    normalize_icp_content_with_startup_checks,
    normalize_startup_feedback,
)
from .domain.constraint_schema import (
    normalize_icp_content as normalize_constraint_icp_content,
)
from .domain.deepseek import parse_icp_with_deepseek
from .domain.evidence_pipeline import build_search_run_report
from .domain.search_context import build_search_context_with_deepseek


def now() -> datetime:
    return datetime.now().replace(microsecond=0)


def normalize_icp_content(icp_content: dict[str, Any], raw_prompt: str = "") -> dict[str, Any]:
    return normalize_constraint_icp_content(icp_content)


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _json_loads(value: Any, default: Any) -> Any:
    if value is None or value == "":
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(str(value))
    except (TypeError, json.JSONDecodeError):
        return default


def get_icp_policy() -> dict[str, Any]:
    return icp_policy_overview()


class SalesTaskService:
    """销售获客任务服务层"""

    @classmethod
    async def create_task_from_prompt(cls, *, auth: AuthSchema, raw_prompt: str) -> dict[str, Any]:
        parse_result, warning = await asyncio.to_thread(parse_icp_with_deepseek, raw_prompt)
        task_name = parse_result.pop("_task_name", None) or raw_prompt[:60] or "获客需求拆解任务"
        icp_content = normalize_icp_content(parse_result, raw_prompt=raw_prompt)
        startup_feedback = normalize_startup_feedback(parse_result)
        task_id = generate_snowflake_id()
        task_icp_id = generate_snowflake_id()
        current = now()
        status = "1" if startup_feedback["canStart"] else "0"

        await SalesTaskCRUD(auth).create_task_with_icp(
            task_id=task_id,
            task_icp_id=task_icp_id,
            task_name=task_name,
            raw_prompt=raw_prompt,
            status=status,
            startup_feedback=_json_dumps(startup_feedback),
            icp_content=_json_dumps(icp_content),
            now=current,
        )
        return await cls.get_task(auth=auth, task_id=task_id, warning=warning, startup_feedback=startup_feedback)

    @classmethod
    async def get_task(
        cls,
        *,
        auth: AuthSchema,
        task_id: int,
        warning: str | None = None,
        startup_feedback: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        row = await SalesTaskCRUD(auth).get_task(task_id)
        if not row:
            raise CustomException(msg="任务不存在")

        icp_content = normalize_icp_content(
            _json_loads(row.get("icp_content"), {}),
            raw_prompt=row.get("raw_prompt") or "",
        )
        if startup_feedback is None:
            startup_feedback = normalize_startup_feedback(
                _json_loads(row.get("startup_feedback"), {}),
                default_can_start=row.get("status") == "1",
            )

        result = dict(row)
        result.pop("startup_feedback", None)
        result["icp_content"] = icp_content
        result["canStart"] = startup_feedback["canStart"]
        result["missing"] = startup_feedback["missing"]
        result["startupChecks"] = startup_feedback["startupChecks"]
        if warning:
            result["warning"] = warning
        return result

    @classmethod
    async def continue_task(
        cls,
        *,
        auth: AuthSchema,
        task_id: int,
        icp_content: dict[str, Any],
        startup_checks: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        existing_task = await cls.get_task(auth=auth, task_id=task_id)
        if "requirements" not in icp_content:
            icp_content = {
                **icp_content,
                "requirements": existing_task.get("icp_content", {}).get("requirements", []),
            }
        normalized_icp = normalize_icp_content_with_startup_checks(icp_content, startup_checks)
        startup_feedback = build_startup_feedback({"startupChecks": startup_checks or []})
        current = now()
        status = "1" if startup_feedback["canStart"] else "0"

        await SalesTaskCRUD(auth).update_task_icp(
            task_id=task_id,
            status=status,
            startup_feedback=_json_dumps(startup_feedback),
            icp_content=_json_dumps(normalized_icp),
            now=current,
        )
        task = await cls.get_task(auth=auth, task_id=task_id, startup_feedback=startup_feedback)
        task["can_continue"] = startup_feedback["canStart"]
        return task

    @classmethod
    async def preview_search_context(cls, *, auth: AuthSchema, task_id: int) -> dict[str, Any]:
        task = await cls.get_task(auth=auth, task_id=task_id)
        if not task["canStart"]:
            return {
                "task_id": task_id,
                "status": "blocked",
                "error_code": "task_not_search_ready",
                "message": "任务缺少启动信息，不能生成搜索上下文。",
                "items": [],
            }

        context = await asyncio.to_thread(build_search_context_with_deepseek, task["icp_content"])
        return {
            "task_id": task_id,
            "status": "ready",
            "items": context["items"],
        }

    @classmethod
    async def preview_search_run_report(
        cls,
        *,
        auth: AuthSchema,
        task_id: int,
        search_results: list[dict[str, Any]],
        search_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        task = await cls.get_task(auth=auth, task_id=task_id)
        run_db_id = generate_snowflake_id()
        run_id = f"run_{run_db_id}"

        if not task["canStart"]:
            report = cls._blocked_search_run_report(
                task=task,
                task_id=task_id,
                run_id=run_id,
                search_context=search_context,
            )
            await cls._save_search_run(
                auth=auth,
                run_db_id=run_db_id,
                task_id=task_id,
                report=report,
                status="blocked",
                error_message="任务缺少启动信息，不能生成搜索运行报告。",
            )
            return report

        context = search_context or await asyncio.to_thread(
            build_search_context_with_deepseek,
            task["icp_content"],
        )
        report = build_search_run_report(
            icp_content=task["icp_content"],
            search_context=context,
            search_results=search_results,
            task_id=task_id,
            raw_prompt=task.get("raw_prompt"),
            run_id=run_id,
            mode="fixture",
        )
        await cls._save_search_run(
            auth=auth,
            run_db_id=run_db_id,
            task_id=task_id,
            report=report,
            status=report.get("run", {}).get("status", "completed"),
            error_message=None,
        )
        return report

    @staticmethod
    def _blocked_search_run_report(
        *,
        task: dict[str, Any],
        task_id: int,
        run_id: str,
        search_context: dict[str, Any] | None,
    ) -> dict[str, Any]:
        return {
            "run": {
                "run_id": run_id,
                "task_id": task_id,
                "status": "blocked",
                "mode": "fixture",
                "pipeline_version": "s2.v1",
            },
            "input_snapshot": {
                "raw_prompt": task.get("raw_prompt"),
                "icp_content": task["icp_content"],
                "search_context": search_context or {"items": []},
            },
            "steps": [
                {
                    "step": "startup_gate",
                    "status": "blocked",
                    "error_code": "task_not_search_ready",
                    "message": "任务缺少启动信息，不能生成搜索运行报告。",
                }
            ],
            "retrieved_results": [],
            "company_profiles": [],
            "quality_summary": {
                "input_result_count": 0,
                "accepted_result_count": 0,
                "rejected_input_count": 0,
                "unique_domains": 0,
                "used_result_count": 0,
                "no_evidence_result_count": 0,
                "profile_count": 0,
                "candidate": 0,
                "uncertain": 0,
                "rejected": 0,
                "excluded_conflicts": 0,
            },
            "diagnostics": {
                "weak_steps": [
                    {
                        "step": "startup_gate",
                        "problem": "任务缺少启动信息。",
                        "suggestion": "先补充产品、服务、品类或业务方向。",
                    }
                ],
                "rejected_input_reasons": {},
                "errors": [],
            },
        }

    @staticmethod
    async def _save_search_run(
        *,
        auth: AuthSchema,
        run_db_id: int,
        task_id: int,
        report: dict[str, Any],
        status: str,
        error_message: str | None,
    ) -> None:
        await SalesSearchRunCRUD(auth).create_search_run(
            run_id=run_db_id,
            task_id=task_id,
            run_type=report.get("run", {}).get("mode", "fixture"),
            status=status,
            report_json=_json_dumps(report),
            error_message=error_message,
            now=now(),
        )
