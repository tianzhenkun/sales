from datetime import datetime
from typing import Any

from app.api.v1.system.auth.schema import AuthSchema
from app.core.base_crud import CRUDBase
from app.core.exceptions import CustomException

from .model import SalesSearchRunModel, SalesTaskModel


def tenant_id_from_auth(auth: AuthSchema) -> str:
    if auth and auth.user:
        return str(getattr(auth.user, "tenant_id", "") or "000000")
    return "000000"


def user_id_from_auth(auth: AuthSchema) -> int | None:
    if auth and auth.user:
        return getattr(auth.user, "id", None)
    return None


def dept_id_from_auth(auth: AuthSchema) -> int | None:
    if auth and auth.user:
        return getattr(auth.user, "dept_id", None)
    return None


class SalesTaskCRUD(CRUDBase[SalesTaskModel, None, None]):
    """销售获客任务数据层"""

    def __init__(self, auth: AuthSchema) -> None:
        self.auth = auth
        super().__init__(model=SalesTaskModel, auth=auth)

    async def create_task_with_icp(
        self,
        *,
        task_id: int,
        task_icp_id: int,
        task_name: str,
        raw_prompt: str,
        status: str,
        startup_feedback: str,
        icp_content: str,
        now: datetime,
    ) -> None:
        tenant_id = tenant_id_from_auth(self.auth)
        user_id = user_id_from_auth(self.auth)
        dept_id = dept_id_from_auth(self.auth)
        await self.raw_execute(
            """
            INSERT INTO sales_task (
                id, tenant_id, task_name, raw_prompt, status, startup_feedback,
                create_by, create_dept, create_time, update_by, update_time
            ) VALUES (
                :id, :tenant_id, :task_name, :raw_prompt, :status, :startup_feedback,
                :create_by, :create_dept, :create_time, :update_by, :update_time
            )
            """,
            {
                "id": task_id,
                "tenant_id": tenant_id,
                "task_name": task_name,
                "raw_prompt": raw_prompt,
                "status": status,
                "startup_feedback": startup_feedback,
                "create_by": user_id,
                "create_dept": dept_id,
                "create_time": now,
                "update_by": user_id,
                "update_time": now,
            },
        )
        await self.raw_execute(
            """
            INSERT INTO sales_task_icp (
                id, tenant_id, task_id, icp_content,
                create_by, create_dept, create_time, update_by, update_time
            ) VALUES (
                :id, :tenant_id, :task_id, :icp_content,
                :create_by, :create_dept, :create_time, :update_by, :update_time
            )
            """,
            {
                "id": task_icp_id,
                "tenant_id": tenant_id,
                "task_id": task_id,
                "icp_content": icp_content,
                "create_by": user_id,
                "create_dept": dept_id,
                "create_time": now,
                "update_by": user_id,
                "update_time": now,
            },
        )

    async def get_task(self, task_id: int) -> dict[str, Any] | None:
        return await self.raw_one(
            """
            SELECT
                t.id, t.tenant_id, t.task_name, t.raw_prompt, t.status, t.startup_feedback,
                t.create_by, t.create_dept, t.create_time, t.update_by, t.update_time,
                i.id AS task_icp_id, i.icp_content
            FROM sales_task t
            LEFT JOIN sales_task_icp i
                ON i.task_id = t.id AND i.tenant_id = t.tenant_id
            WHERE t.id = :task_id AND t.tenant_id = :tenant_id
            """,
            {"task_id": task_id, "tenant_id": tenant_id_from_auth(self.auth)},
        )

    async def update_task_icp(
        self,
        *,
        task_id: int,
        status: str,
        startup_feedback: str,
        icp_content: str,
        now: datetime,
    ) -> None:
        tenant_id = tenant_id_from_auth(self.auth)
        user_id = user_id_from_auth(self.auth)
        result = await self.raw_execute(
            """
            UPDATE sales_task_icp
            SET icp_content = :icp_content, update_by = :update_by, update_time = :update_time
            WHERE task_id = :task_id AND tenant_id = :tenant_id
            """,
            {
                "icp_content": icp_content,
                "update_by": user_id,
                "update_time": now,
                "task_id": task_id,
                "tenant_id": tenant_id,
            },
        )
        if result.rowcount == 0:
            raise CustomException(msg="任务ICP不存在")

        result = await self.raw_execute(
            """
            UPDATE sales_task
            SET status = :status, startup_feedback = :startup_feedback,
                update_by = :update_by, update_time = :update_time
            WHERE id = :task_id AND tenant_id = :tenant_id
            """,
            {
                "status": status,
                "startup_feedback": startup_feedback,
                "update_by": user_id,
                "update_time": now,
                "task_id": task_id,
                "tenant_id": tenant_id,
            },
        )
        if result.rowcount == 0:
            raise CustomException(msg="任务不存在")


class SalesSearchRunCRUD(CRUDBase[SalesSearchRunModel, None, None]):
    """销售搜索运行报告数据层"""

    def __init__(self, auth: AuthSchema) -> None:
        self.auth = auth
        super().__init__(model=SalesSearchRunModel, auth=auth)

    async def create_search_run(
        self,
        *,
        run_id: int,
        task_id: int,
        run_type: str,
        status: str,
        report_json: str,
        error_message: str | None,
        now: datetime,
    ) -> None:
        tenant_id = tenant_id_from_auth(self.auth)
        user_id = user_id_from_auth(self.auth)
        dept_id = dept_id_from_auth(self.auth)
        await self.raw_execute(
            """
            INSERT INTO sales_search_run (
                id, tenant_id, task_id, run_type, status, report_json, error_message,
                create_by, create_dept, create_time, update_by, update_time
            ) VALUES (
                :id, :tenant_id, :task_id, :run_type, :status, :report_json, :error_message,
                :create_by, :create_dept, :create_time, :update_by, :update_time
            )
            """,
            {
                "id": run_id,
                "tenant_id": tenant_id,
                "task_id": task_id,
                "run_type": run_type,
                "status": status,
                "report_json": report_json,
                "error_message": error_message,
                "create_by": user_id,
                "create_dept": dept_id,
                "create_time": now,
                "update_by": user_id,
                "update_time": now,
            },
        )
