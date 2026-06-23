from typing import Annotated

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse

from app.api.v1.system.auth.schema import AuthSchema
from app.common.response import SuccessResponse
from app.core.dependencies import get_current_user
from app.core.logger import log
from app.core.router_class import OperationLogRoute

from .schema import ContinueTaskRequest, ParseTaskRequest, SearchRunReportPreviewRequest
from .service import SalesTaskService, get_icp_policy

SalesRouter = APIRouter(route_class=OperationLogRoute, tags=["销售获客"])


@SalesRouter.get("/icp/policy", summary="查询ICP策略")
async def get_icp_policy_controller() -> JSONResponse:
    result = get_icp_policy()
    log.info("查询销售ICP策略成功")
    return SuccessResponse(data=result, msg="查询成功")


@SalesRouter.post("/tasks/parse", summary="解析销售获客需求")
async def parse_task_controller(
    payload: ParseTaskRequest,
    auth: Annotated[AuthSchema, Depends(get_current_user)],
) -> JSONResponse:
    result = await SalesTaskService.create_task_from_prompt(
        auth=auth,
        raw_prompt=payload.raw_prompt,
    )
    log.info(f"销售获客任务解析成功 taskId={result.get('id')}")
    return SuccessResponse(data=result, msg="解析成功")


@SalesRouter.get("/tasks/{task_id}", summary="查询销售获客任务")
async def get_task_controller(
    task_id: Annotated[int, Path(description="任务ID")],
    auth: Annotated[AuthSchema, Depends(get_current_user)],
) -> JSONResponse:
    result = await SalesTaskService.get_task(auth=auth, task_id=task_id)
    log.info(f"查询销售获客任务成功 taskId={task_id}")
    return SuccessResponse(data=result, msg="查询成功")


@SalesRouter.post("/tasks/{task_id}/continue", summary="补充销售获客任务")
async def continue_task_controller(
    task_id: Annotated[int, Path(description="任务ID")],
    payload: ContinueTaskRequest,
    auth: Annotated[AuthSchema, Depends(get_current_user)],
) -> JSONResponse:
    result = await SalesTaskService.continue_task(
        auth=auth,
        task_id=task_id,
        icp_content=payload.icp_content,
        startup_checks=payload.startup_checks,
    )
    log.info(f"销售获客任务补充成功 taskId={task_id}")
    return SuccessResponse(data=result, msg="补充成功")


@SalesRouter.post("/tasks/{task_id}/search/context/preview", summary="预览搜索上下文")
async def preview_search_context_controller(
    task_id: Annotated[int, Path(description="任务ID")],
    auth: Annotated[AuthSchema, Depends(get_current_user)],
) -> JSONResponse:
    result = await SalesTaskService.preview_search_context(auth=auth, task_id=task_id)
    log.info(f"销售搜索上下文预览成功 taskId={task_id} status={result.get('status')}")
    return SuccessResponse(data=result, msg="生成成功")


@SalesRouter.post("/tasks/{task_id}/search/run/preview", summary="预览搜索运行报告")
async def preview_search_run_report_controller(
    task_id: Annotated[int, Path(description="任务ID")],
    payload: SearchRunReportPreviewRequest,
    auth: Annotated[AuthSchema, Depends(get_current_user)],
) -> JSONResponse:
    result = await SalesTaskService.preview_search_run_report(
        auth=auth,
        task_id=task_id,
        search_results=payload.search_results,
        search_context=payload.search_context,
    )
    log.info(
        f"销售搜索运行报告预览成功 taskId={task_id} status={result.get('run', {}).get('status')}"
    )
    return SuccessResponse(data=result, msg="生成成功")


@SalesRouter.post("/tasks/{task_id}/evidence/preview", summary="预览搜索运行报告（兼容路径）")
async def preview_search_run_report_legacy_controller(
    task_id: Annotated[int, Path(description="任务ID")],
    payload: SearchRunReportPreviewRequest,
    auth: Annotated[AuthSchema, Depends(get_current_user)],
) -> JSONResponse:
    result = await SalesTaskService.preview_search_run_report(
        auth=auth,
        task_id=task_id,
        search_results=payload.search_results,
        search_context=payload.search_context,
    )
    log.info(
        f"销售搜索运行报告兼容预览成功 taskId={task_id} status={result.get('run', {}).get('status')}"
    )
    return SuccessResponse(data=result, msg="生成成功")
