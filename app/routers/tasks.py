"""
任务 API 路由
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app import crud, schemas
from app.scheduler import scheduler
from app.executor import trigger_task_manually

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


# ============ Task Runs (放在前面避免路由冲突) ============
@router.get("/runs", response_model=schemas.TaskRunListResponse, summary="获取所有执行历史")
def list_all_runs(
    skip: int = Query(0, ge=0, description="跳过数量"),
    limit: int = Query(20, ge=1, le=100, description="返回数量"),
    status: Optional[str] = Query(None, description="按状态筛选"),
    db: Session = Depends(get_db)
):
    """获取所有任务的执行历史记录"""
    total, runs = crud.get_task_runs(db, skip=skip, limit=limit, status=status)
    return schemas.TaskRunListResponse(total=total, items=runs)


@router.get("/runs/{run_id}", response_model=schemas.TaskRunResponse, summary="获取执行记录详情")
def get_task_run(run_id: int, db: Session = Depends(get_db)):
    """获取单个执行记录详情"""
    db_run = crud.get_task_run(db, run_id)
    if not db_run:
        raise HTTPException(status_code=404, detail="Task run not found")
    return db_run


# ============ Task CRUD ============
@router.post("", response_model=schemas.TaskResponse, summary="创建任务")
def create_task(task: schemas.TaskCreate, db: Session = Depends(get_db)):
    """创建新的定时任务"""
    # 验证 payload 是否为有效 JSON
    try:
        import json
        json.loads(task.payload)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON in payload")
    
    # 创建任务
    db_task = crud.create_task(db, task)
    
    # 如果任务启用，添加到调度器
    if db_task.is_active:
        scheduler.add_job(db_task.id, db_task.cron_expr, db_task.timezone)
    
    return db_task


@router.get("", response_model=schemas.TaskListResponse, summary="获取任务列表")
def list_tasks(
    skip: int = Query(0, ge=0, description="跳过数量"),
    limit: int = Query(20, ge=1, le=100, description="返回数量"),
    is_active: Optional[bool] = Query(None, description="按启用状态筛选"),
    db: Session = Depends(get_db)
):
    """获取任务列表"""
    total, tasks = crud.get_tasks(db, skip=skip, limit=limit, is_active=is_active)
    return schemas.TaskListResponse(total=total, items=tasks)


@router.get("/{task_id}", response_model=schemas.TaskResponse, summary="获取任务详情")
def get_task(task_id: int, db: Session = Depends(get_db)):
    """获取单个任务详情"""
    db_task = crud.get_task(db, task_id)
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    return db_task


@router.put("/{task_id}", response_model=schemas.TaskResponse, summary="更新任务")
def update_task(task_id: int, task: schemas.TaskUpdate, db: Session = Depends(get_db)):
    """更新任务信息"""
    # 验证 payload 是否为有效 JSON（如果提供）
    if task.payload:
        try:
            import json
            json.loads(task.payload)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON in payload")
    
    db_task = crud.update_task(db, task_id, task)
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # 更新调度器
    if task.cron_expr or task.timezone:
        if db_task.is_active:
            scheduler.update_job(db_task.id, db_task.cron_expr, db_task.timezone)
    
    # 如果 is_active 被修改
    if task.is_active is not None:
        if task.is_active:
            scheduler.add_job(db_task.id, db_task.cron_expr, db_task.timezone)
        else:
            scheduler.remove_job(db_task.id)
    
    return db_task


@router.delete("/{task_id}", response_model=schemas.MessageResponse, summary="删除任务")
def delete_task(task_id: int, db: Session = Depends(get_db)):
    """删除任务"""
    if not crud.delete_task(db, task_id):
        raise HTTPException(status_code=404, detail="Task not found")
    
    # 从调度器移除
    scheduler.remove_job(task_id)
    
    return schemas.MessageResponse(message="Task deleted successfully")


# ============ Task Control ============
@router.post("/{task_id}/start", response_model=schemas.MessageResponse, summary="启动任务")
def start_task(task_id: int, db: Session = Depends(get_db)):
    """启动任务（启用调度）"""
    db_task = crud.toggle_task(db, task_id, True)
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    scheduler.add_job(db_task.id, db_task.cron_expr, db_task.timezone)
    
    return schemas.MessageResponse(message="Task started successfully")


@router.post("/{task_id}/stop", response_model=schemas.MessageResponse, summary="停止任务")
def stop_task(task_id: int, db: Session = Depends(get_db)):
    """停止任务（禁用调度）"""
    db_task = crud.toggle_task(db, task_id, False)
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    scheduler.remove_job(db_task.id)
    
    return schemas.MessageResponse(message="Task stopped successfully")


@router.post("/{task_id}/trigger", response_model=schemas.TaskRunResponse, summary="手动触发任务")
def trigger_task(task_id: int, db: Session = Depends(get_db)):
    """手动触发任务执行"""
    db_task = crud.get_task(db, task_id)
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    # 执行任务
    task_run = trigger_task_manually(task_id)
    if not task_run:
        raise HTTPException(status_code=500, detail="Failed to trigger task")
    
    return task_run


# ============ Task Runs ============
@router.get("/{task_id}/runs", response_model=schemas.TaskRunListResponse, summary="获取任务执行历史")
def list_task_runs(
    task_id: int,
    skip: int = Query(0, ge=0, description="跳过数量"),
    limit: int = Query(20, ge=1, le=100, description="返回数量"),
    status: Optional[str] = Query(None, description="按状态筛选"),
    db: Session = Depends(get_db)
):
    """获取任务的执行历史记录"""
    # 验证任务存在
    db_task = crud.get_task(db, task_id)
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    total, runs = crud.get_task_runs(db, task_id=task_id, skip=skip, limit=limit, status=status)
    return schemas.TaskRunListResponse(total=total, items=runs)


@router.get("/runs/{run_id}", response_model=schemas.TaskRunResponse, summary="获取执行记录详情")
def get_task_run(run_id: int, db: Session = Depends(get_db)):
    """获取单个执行记录详情"""
    db_run = crud.get_task_run(db, run_id)
    if not db_run:
        raise HTTPException(status_code=404, detail="Task run not found")
    return db_run


@router.get("/runs", response_model=schemas.TaskRunListResponse, summary="获取所有执行历史")
def list_all_runs(
    skip: int = Query(0, ge=0, description="跳过数量"),
    limit: int = Query(20, ge=1, le=100, description="返回数量"),
    status: Optional[str] = Query(None, description="按状态筛选"),
    db: Session = Depends(get_db)
):
    """获取所有任务的执行历史记录"""
    total, runs = crud.get_task_runs(db, skip=skip, limit=limit, status=status)
    return schemas.TaskRunListResponse(total=total, items=runs)