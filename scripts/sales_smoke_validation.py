# ruff: noqa: E402
import asyncio
import json
import os
import sys
from pathlib import Path

from sqlalchemy import text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.api.v1.system.auth.schema import AuthSchema
from app.api.v1.system.user.model import UserModel
from app.core.database import async_db_session, async_engine
from app.plugin.module_sales.model import SalesSearchRunModel, SalesTaskIcpModel, SalesTaskModel
from app.plugin.module_sales.service import SalesTaskService

RAW_PROMPT = os.getenv("SALES_SMOKE_PROMPT", "找沙特工业阀门进口商，不要维修服务商")
TENANT_ID = os.getenv("SALES_SMOKE_TENANT_ID", "sales_migration_test")
CLEANUP = os.getenv("SALES_SMOKE_CLEANUP", "true").lower() != "false"


def _auth(db) -> AuthSchema:
    user = UserModel()
    user.user_id = int(os.getenv("SALES_SMOKE_USER_ID", "900001"))
    user.user_name = "sales_smoke"
    user.nick_name = "sales_smoke"
    user.tenant_id = TENANT_ID
    user.dept_id = int(os.getenv("SALES_SMOKE_DEPT_ID", "900001"))
    auth = AuthSchema(db=db, check_data_scope=False)
    auth.user = user
    return auth


async def _create_sales_tables() -> None:
    async with async_engine.begin() as conn:
        for table in (
            SalesTaskModel.__table__,
            SalesTaskIcpModel.__table__,
            SalesSearchRunModel.__table__,
        ):
            await conn.run_sync(lambda sync_conn, target=table: target.create(sync_conn, checkfirst=True))


async def _cleanup(task_id: int) -> None:
    async with async_db_session() as db:
        async with db.begin():
            await db.execute(
                text("DELETE FROM sales_search_run WHERE tenant_id = :tenant_id AND task_id = :task_id"),
                {"tenant_id": TENANT_ID, "task_id": task_id},
            )
            await db.execute(
                text("DELETE FROM sales_task_icp WHERE tenant_id = :tenant_id AND task_id = :task_id"),
                {"tenant_id": TENANT_ID, "task_id": task_id},
            )
            await db.execute(
                text("DELETE FROM sales_task WHERE tenant_id = :tenant_id AND id = :task_id"),
                {"tenant_id": TENANT_ID, "task_id": task_id},
            )


async def main() -> None:
    await _create_sales_tables()

    async with async_db_session() as db:
        async with db.begin():
            auth = _auth(db)
            task = await SalesTaskService.create_task_from_prompt(auth=auth, raw_prompt=RAW_PROMPT)
            report = await SalesTaskService.preview_search_run_report(
                auth=auth,
                task_id=task["id"],
                search_results=[
                    {
                        "url": "https://abcvalve.example/products",
                        "company_name": "ABC Valve Trading",
                        "snippet": (
                            "ABC supplies industrial valves for oil and gas customers "
                            "and importers in Saudi Arabia."
                        ),
                    }
                ],
            )
            task_id = task["id"]
            run_id = report["run"]["run_id"]

    async with async_db_session() as db:
        async with db.begin():
            row = (
                await db.execute(
                    text(
                        """
                        SELECT report_json
                        FROM sales_search_run
                        WHERE tenant_id = :tenant_id AND task_id = :task_id
                        ORDER BY create_time DESC
                        LIMIT 1
                        """
                    ),
                    {"tenant_id": TENANT_ID, "task_id": task_id},
                )
            ).fetchone()
            if not row:
                raise RuntimeError("search run report was not persisted")
            saved_report = json.loads(row._mapping["report_json"])

    if CLEANUP:
        await _cleanup(task_id)

    print(
        json.dumps(
            {
                "ok": True,
                "tenant_id": TENANT_ID,
                "task_id": task_id,
                "can_start": task["canStart"],
                "run_id": run_id,
                "run_status": saved_report["run"]["status"],
                "search_context_items": len(saved_report["input_snapshot"]["search_context"]["items"]),
                "profile_count": saved_report["quality_summary"]["profile_count"],
                "candidate": saved_report["quality_summary"]["candidate"],
                "cleanup": CLEANUP,
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
