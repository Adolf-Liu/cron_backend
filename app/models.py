from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base
import json


class Task(Base):
    """定时任务模型"""
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    description = Column(Text, nullable=True)
    cron_expr = Column(String(100), nullable=False)  # cron 表达式
    timezone = Column(String(50), default="Asia/Shanghai")  # 时区
    payload = Column(Text, nullable=False)  # JSON 字符串，包含 graph_name, input, config
    is_active = Column(Boolean, default=True)  # 是否启用
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    # 关联执行记录 - 删除任务时级联删除历史记录
    runs = relationship("TaskRun", back_populates="task", cascade="all, delete-orphan")

    def get_payload_dict(self):
        """获取 payload 的字典形式"""
        try:
            return json.loads(self.payload) if self.payload else {}
        except json.JSONDecodeError:
            return {}

    def __repr__(self):
        return f"<Task(id={self.id}, name='{self.name}', cron='{self.cron_expr}')>"


class TaskRun(Base):
    """任务执行记录模型"""
    __tablename__ = "task_runs"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="queued", index=True)  # queued/running/succeeded/failed/skipped
    input_snapshot = Column(Text, nullable=True)  # 执行时的 input 快照
    result = Column(Text, nullable=True)  # 执行结果
    error = Column(Text, nullable=True)  # 错误信息
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    duration_ms = Column(Integer, nullable=True)  # 执行耗时（毫秒）
    created_at = Column(DateTime, server_default=func.now())

    # 关联任务
    task = relationship("Task", back_populates="runs")

    def __repr__(self):
        return f"<TaskRun(id={self.id}, task_id={self.task_id}, status='{self.status}')>"