from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import Optional, List
from app.models import Task, TaskRun
from app.schemas import TaskCreate, TaskUpdate
import json


# ============ Task CRUD ============
def create_task(db: Session, task: TaskCreate) -> Task:
    """创建任务"""
    db_task = Task(
        name=task.name,
        description=task.description,
        cron_expr=task.cron_expr,
        timezone=task.timezone,
        payload=task.payload,
        is_active=task.is_active
    )
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task


def get_task(db: Session, task_id: int) -> Optional[Task]:
    """获取单个任务"""
    return db.query(Task).filter(Task.id == task_id).first()


def get_tasks(db: Session, skip: int = 0, limit: int = 100, is_active: Optional[bool] = None) -> tuple[int, List[Task]]:
    """获取任务列表"""
    query = db.query(Task)
    if is_active is not None:
        query = query.filter(Task.is_active == is_active)
    total = query.count()
    tasks = query.order_by(Task.created_at.desc()).offset(skip).limit(limit).all()
    return total, tasks


def update_task(db: Session, task_id: int, task: TaskUpdate) -> Optional[Task]:
    """更新任务"""
    db_task = get_task(db, task_id)
    if not db_task:
        return None
    
    update_data = task.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_task, key, value)
    
    db.commit()
    db.refresh(db_task)
    return db_task


def delete_task(db: Session, task_id: int) -> bool:
    """删除任务"""
    db_task = get_task(db, task_id)
    if not db_task:
        return False
    
    db.delete(db_task)
    db.commit()
    return True


def toggle_task(db: Session, task_id: int, is_active: bool) -> Optional[Task]:
    """切换任务启用状态"""
    db_task = get_task(db, task_id)
    if not db_task:
        return None
    
    db_task.is_active = is_active
    db.commit()
    db.refresh(db_task)
    return db_task


# ============ TaskRun CRUD ============
def create_task_run(db: Session, task_id: int, status: str = "queued", input_snapshot: Optional[str] = None) -> TaskRun:
    """创建执行记录"""
    db_run = TaskRun(
        task_id=task_id,
        status=status,
        input_snapshot=input_snapshot
    )
    db.add(db_run)
    db.commit()
    db.refresh(db_run)
    return db_run


def get_task_run(db: Session, run_id: int) -> Optional[TaskRun]:
    """获取单个执行记录"""
    return db.query(TaskRun).filter(TaskRun.id == run_id).first()


def get_task_runs(db: Session, task_id: Optional[int] = None, skip: int = 0, limit: int = 100, status: Optional[str] = None) -> tuple[int, List[TaskRun]]:
    """获取执行记录列表"""
    query = db.query(TaskRun)
    if task_id:
        query = query.filter(TaskRun.task_id == task_id)
    if status:
        query = query.filter(TaskRun.status == status)
    total = query.count()
    runs = query.order_by(TaskRun.created_at.desc()).offset(skip).limit(limit).all()
    return total, runs


def update_task_run(db: Session, run_id: int, **kwargs) -> Optional[TaskRun]:
    """更新执行记录"""
    db_run = get_task_run(db, run_id)
    if not db_run:
        return None
    
    for key, value in kwargs.items():
        if hasattr(db_run, key):
            setattr(db_run, key, value)
    
    db.commit()
    db.refresh(db_run)
    return db_run


def has_running_task(db: Session, task_id: int) -> bool:
    """检查任务是否有正在执行的记录"""
    count = db.query(TaskRun).filter(
        and_(TaskRun.task_id == task_id, TaskRun.status == "running")
    ).count()
    return count > 0


def get_running_run_for_task(db: Session, task_id: int) -> Optional[TaskRun]:
    """获取任务的正在执行记录"""
    return db.query(TaskRun).filter(
        and_(TaskRun.task_id == task_id, TaskRun.status == "running")
    ).first()