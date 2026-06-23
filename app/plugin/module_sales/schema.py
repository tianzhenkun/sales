from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class SalesBaseSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class ParseTaskRequest(SalesBaseSchema):
    raw_prompt: str = Field(..., min_length=1, description="用户原始获客需求")


class ContinueTaskRequest(SalesBaseSchema):
    icp_content: dict[str, Any] = Field(default_factory=dict, description="补充后的ICP内容")
    startup_checks: list[dict[str, Any]] = Field(default_factory=list, description="启动项校验结果")


class SearchRunReportPreviewRequest(SalesBaseSchema):
    search_results: list[dict[str, Any]] = Field(default_factory=list, description="搜索结果样本")
    search_context: dict[str, Any] | None = Field(default=None, description="搜索上下文；为空时自动生成")
