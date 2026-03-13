from pydantic import BaseModel, Field
from typing import Optional, Any, Dict
from datetime import datetime
import json


# ============ Payload Schema ============
class PayloadSchema(BaseModel):
    """任务 payload 结构"""
    graph_name: str = Field(..., description="LangGraph 图名称")
    input: Dict[str, Any] = Field(default_factory=dict, description="输入数据")
    config: Dict[str, Any] = Field(default_factory=dict, description="配置信息")


# ============ Task Schemas ============
class TaskBase(BaseModel):
    """任务基础模型"""
    name: str = Field(..., min_length=1, max_length=255, description="任务名称")
    description: Optional[str] = Field(None, description="任务描述")
    cron_expr: str = Field(..., min_length=1, max_length=100, description="Cron 表达式")
    timezone: str = Field(default="Asia/Shanghai", max_length=50, description="时区")
    payload: str = Field(..., description="JSON 格式的 payload")
    is_active: bool = Field(default=True, description="是否启用")


class TaskCreate(TaskBase):
    """创建任务请求模型"""
    pass


class TaskUpdate(BaseModel):
    """更新任务请求模型"""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    cron_expr: Optional[str] = Field(None, min_length=1, max_length=100)
    timezone: Optional[str] = Field(None, max_length=50)
    payload: Optional[str] = None
    is_active: Optional[bool] = None


class TaskResponse(TaskBase):
    """任务响应模型"""
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TaskListResponse(BaseModel):
    """任务列表响应"""
    total: int
    items: list[TaskResponse]


# ============ TaskRun Schemas ============
class TaskRunBase(BaseModel):
    """执行记录基础模型"""
    task_id: int
    status: str
    input_snapshot: Optional[str] = None
    result: Optional[str] = None
    error: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    duration_ms: Optional[int] = None


class TaskRunResponse(TaskRunBase):
    """执行记录响应模型"""
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class TaskRunListResponse(BaseModel):
    """执行记录列表响应"""
    total: int
    items: list[TaskRunResponse]


# ============ Cron Validate Schema ============
class CronValidateRequest(BaseModel):
    """Cron 校验请求"""
    cron_expr: str = Field(..., description="Cron 表达式")
    timezone: str = Field(default="Asia/Shanghai", description="时区")


class CronValidateResponse(BaseModel):
    """Cron 校验响应"""
    valid: bool
    next_runs: Optional[list[str]] = None
    error: Optional[str] = None


# ============ Common Schemas ============
class MessageResponse(BaseModel):
    """通用消息响应"""
    message: str
    detail: Optional[str] = None