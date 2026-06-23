from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import MappedBase


class SalesTaskModel(MappedBase):
    """销售获客任务表"""

    __tablename__: str = "sales_task"
    __table_args__: dict[str, str] = {"comment": "销售获客任务表"}
    __permission_strategy__ = None

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="任务ID")
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True, comment="租户编号")
    task_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="任务名称")
    raw_prompt: Mapped[str] = mapped_column(Text, nullable=False, comment="用户原始需求")
    status: Mapped[str] = mapped_column(String(1), nullable=False, default="0", comment="状态：0待补充 1可搜索")
    startup_feedback: Mapped[str] = mapped_column(Text, nullable=False, default="{}", comment="启动校验反馈JSON")
    create_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="创建者")
    create_dept: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="创建部门")
    create_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="创建时间")
    update_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="更新者")
    update_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="更新时间")


class SalesTaskIcpModel(MappedBase):
    """销售获客任务ICP表"""

    __tablename__: str = "sales_task_icp"
    __table_args__: dict[str, str] = {"comment": "销售获客任务ICP表"}
    __permission_strategy__ = None

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="ICP ID")
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True, comment="租户编号")
    task_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="任务ID")
    icp_content: Mapped[str] = mapped_column(Text, nullable=False, comment="ICP内容JSON")
    create_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="创建者")
    create_dept: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="创建部门")
    create_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="创建时间")
    update_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="更新者")
    update_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="更新时间")


class SalesSearchRunModel(MappedBase):
    """销售搜索运行报告表"""

    __tablename__: str = "sales_search_run"
    __table_args__: dict[str, str] = {"comment": "销售搜索运行报告表"}
    __permission_strategy__ = None

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, comment="搜索运行ID")
    tenant_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True, comment="租户编号")
    task_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True, comment="任务ID")
    run_type: Mapped[str] = mapped_column(String(32), nullable=False, default="fixture", comment="运行类型")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed", comment="运行状态")
    report_json: Mapped[str] = mapped_column(Text, nullable=False, comment="搜索运行报告JSON")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="错误信息")
    create_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="创建者")
    create_dept: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="创建部门")
    create_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="创建时间")
    update_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True, comment="更新者")
    update_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, comment="更新时间")
