import asyncio
import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.v1.system.auth.schema import AuthSchema
from app.api.v1.system.user.model import UserModel
from app.core.base_model import MappedBase
from app.plugin.module_sales import model as sales_model  # noqa: F401
from app.plugin.module_sales import service


def _auth(db) -> AuthSchema:
    user = UserModel()
    user.user_id = 1001
    user.user_name = "sales_tester"
    user.nick_name = "sales_tester"
    user.tenant_id = "sales_test"
    user.dept_id = 10
    auth = AuthSchema(db=db, check_data_scope=False)
    auth.user = user
    return auth


def test_sales_service_runs_closed_loop_and_persists_report(monkeypatch) -> None:
    def fake_parse(raw_prompt: str):
        assert raw_prompt
        return (
            {
                "_task_name": "工业阀门沙特客户",
                "startupChecks": [
                    {
                        "key": "product_or_service",
                        "passed": True,
                        "evidence": "工业阀门",
                    }
                ],
                "icp": {
                    "required": ["沙特"],
                    "excluded": [],
                    "preferred": [],
                    "requirements": [
                        {
                            "type": "required",
                            "text": "沙特",
                            "attribute_key": "market_scope",
                        }
                    ],
                },
            },
            None,
        )

    def fake_context(icp_content: dict):
        return {
            "items": [
                {
                    "requirement_id": "req_001",
                    "requirement_type": "required",
                    "attribute_key": "market_scope",
                    "original": "沙特",
                    "terms": ["Saudi Arabia", "KSA"],
                },
                {
                    "requirement_id": "req_002",
                    "requirement_type": "required",
                    "attribute_key": "product_or_service",
                    "original": "工业阀门",
                    "terms": ["industrial valves", "industrial valve"],
                },
            ]
        }

    monkeypatch.setattr(service, "parse_icp_with_deepseek", fake_parse)
    monkeypatch.setattr(service, "build_search_context_with_deepseek", fake_context)

    async def scenario() -> None:
        engine = create_async_engine(
            "sqlite+aiosqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        async with engine.begin() as conn:
            await conn.run_sync(MappedBase.metadata.create_all)

        Session = async_sessionmaker(engine, expire_on_commit=False)
        async with Session() as db:
            async with db.begin():
                auth = _auth(db)
                task = await service.SalesTaskService.create_task_from_prompt(
                    auth=auth,
                    raw_prompt="找沙特工业阀门进口商",
                )
                assert task["tenant_id"] == "sales_test"
                assert task["canStart"] is True

                report = await service.SalesTaskService.preview_search_run_report(
                    auth=auth,
                    task_id=task["id"],
                    search_results=[
                        {
                            "url": "https://abcvalve.example/products",
                            "company_name": "ABC Valve",
                            "snippet": "ABC supplies industrial valves for oil and gas customers in Saudi Arabia.",
                        }
                    ],
                )
                assert report["run"]["status"] == "completed"
                assert report["company_profiles"][0]["decision"]["status"] == "candidate"

                row = (
                    await db.execute(
                        text("SELECT report_json FROM sales_search_run WHERE task_id = :task_id"),
                        {"task_id": task["id"]},
                    )
                ).fetchone()
                assert row is not None
                saved_report = json.loads(row._mapping["report_json"])
                assert saved_report["run"]["run_id"] == report["run"]["run_id"]

        await engine.dispose()

    asyncio.run(scenario())
