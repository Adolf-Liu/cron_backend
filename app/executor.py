"""
任务执行器模块
负责执行任务，包含防重入逻辑和 LangGraph ainvoke 接口调用
"""
import json
import traceback
import httpx
from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Task, TaskRun
from app import crud

# LangGraph ainvoke 服务地址
LANGGRAPH_API_URL = "http://localhost:8000/ainvoke"

# 默认用户ID
DEFAULT_USER_ID = "cron_system"


def call_ainvoke_api(graph_name: str, messages: list, session_id: str, user_id: str = DEFAULT_USER_ID, config: dict = None) -> dict:
    """
    调用 LangGraph ainvoke 接口
    
    Args:
        graph_name: 图名称
        messages: 消息列表（从 payload 中获取）
        session_id: 会话ID（格式: session_{task_id}_{run_id}）
        user_id: 用户ID
        config: 配置信息
    
    Returns:
        接口返回结果
    """
    # 构建 config，确保 thread_id 存在
    request_config = config.copy() if config else {}
    if "thread_id" not in request_config:
        request_config["thread_id"] = session_id
    
    # 构建请求数据
    request_data = {
        "graph_name": graph_name,
        "input_data": {
            "messages": messages
        },
        "config": request_config,
        "user_id": user_id,
        "session_id": session_id
    }
    print(request_data)
    # 调用 ainvoke 接口
    with httpx.Client(timeout=300.0) as client:
        response = client.post(LANGGRAPH_API_URL, json=request_data)
        response.raise_for_status()
        return response.json()


def run_task(task_id: int, triggered_manually: bool = False) -> Optional[TaskRun]:
    """
    执行任务的核心逻辑
    
    Args:
        task_id: 任务 ID
        triggered_manually: 是否手动触发
    
    Returns:
        TaskRun 对象或 None
    """
    db: Session = SessionLocal()
    
    try:
        # 获取任务
        task = crud.get_task(db, task_id)
        if not task:
            print(f"Task {task_id} not found")
            return None
        
        # 解析 payload
        try:
            payload = json.loads(task.payload) if task.payload else {}
        except json.JSONDecodeError:
            payload = {}
        
        graph_name = payload.get("graph_name", "agent")
        config = payload.get("config", {})
        
        # 获取消息内容（从 payload 中获取 messages）
        # 如果 payload 中没有 messages，使用 description 作为默认消息
        messages = payload.get("messages", [])
        if not messages:
            # 默认消息使用 description
            default_message = task.description or task.name or "执行定时任务"
            messages = [{"type": "human", "content": default_message}]
        
        # 创建 input_snapshot（先不包含 session_id，因为还没创建 run 记录）
        input_snapshot = json.dumps({
            "graph_name": graph_name,
            "messages": messages,
            "config": config
        }, ensure_ascii=False)
        
        # 防重入检查
        if crud.has_running_task(db, task_id):
            # 创建 skipped 记录
            skipped_run = crud.create_task_run(
                db=db,
                task_id=task_id,
                status="skipped",
                input_snapshot=input_snapshot
            )
            crud.update_task_run(
                db=db,
                run_id=skipped_run.id,
                error="Task skipped: another instance is already running"
            )
            print(f"Task {task_id} skipped - already running")
            return skipped_run
        
        # 创建 queued 记录
        task_run = crud.create_task_run(
            db=db,
            task_id=task_id,
            status="queued",
            input_snapshot=input_snapshot
        )
        
        # 生成 session_id（格式: session_{task_id}_{run_id}）
        session_id = f"session_{task_id}_{task_run.id}"
        
        # 更新 input_snapshot 包含 session_id
        input_snapshot = json.dumps({
            "graph_name": graph_name,
            "messages": messages,
            "session_id": session_id,
            "config": config
        }, ensure_ascii=False)
        crud.update_task_run(
            db=db,
            run_id=task_run.id,
            input_snapshot=input_snapshot
        )
        
        # 更新为 running 状态
        started_at = datetime.now()
        crud.update_task_run(
            db=db,
            run_id=task_run.id,
            status="running",
            started_at=started_at
        )
        
        print(f"Task {task_id} (run_id={task_run.id}) started executing, session_id={session_id}")
        
        try:
            # 调用 LangGraph ainvoke 接口
            result = call_ainvoke_api(
                graph_name=graph_name,
                messages=messages,
                session_id=session_id,
                config=config
            )
            
            # 计算执行时间
            finished_at = datetime.now()
            duration_ms = int((finished_at - started_at).total_seconds() * 1000)
            
            # 更新为成功状态
            crud.update_task_run(
                db=db,
                run_id=task_run.id,
                status="succeeded",
                finished_at=finished_at,
                duration_ms=duration_ms,
                result=json.dumps(result, ensure_ascii=False)
            )
            
            print(f"Task {task_id} (run_id={task_run.id}) succeeded in {duration_ms}ms")
            
        except httpx.HTTPStatusError as e:
            # HTTP 错误
            finished_at = datetime.now()
            duration_ms = int((finished_at - started_at).total_seconds() * 1000)
            error_msg = f"HTTP Error: {e.response.status_code}\n{e.response.text}"
            
            crud.update_task_run(
                db=db,
                run_id=task_run.id,
                status="failed",
                finished_at=finished_at,
                duration_ms=duration_ms,
                error=error_msg
            )
            
            print(f"Task {task_id} (run_id={task_run.id}) failed: {error_msg}")
            
        except httpx.RequestError as e:
            # 网络错误
            finished_at = datetime.now()
            duration_ms = int((finished_at - started_at).total_seconds() * 1000)
            error_msg = f"Network Error: {str(e)}"
            
            crud.update_task_run(
                db=db,
                run_id=task_run.id,
                status="failed",
                finished_at=finished_at,
                duration_ms=duration_ms,
                error=error_msg
            )
            
            print(f"Task {task_id} (run_id={task_run.id}) failed: {error_msg}")
            
        except Exception as e:
            # 其他错误
            finished_at = datetime.now()
            duration_ms = int((finished_at - started_at).total_seconds() * 1000)
            error_msg = f"{str(e)}\n{traceback.format_exc()}"
            
            crud.update_task_run(
                db=db,
                run_id=task_run.id,
                status="failed",
                finished_at=finished_at,
                duration_ms=duration_ms,
                error=error_msg
            )
            
            print(f"Task {task_id} (run_id={task_run.id}) failed: {str(e)}")
        
        # 重新获取更新后的记录
        return crud.get_task_run(db, task_run.id)
        
    except Exception as e:
        print(f"Error running task {task_id}: {str(e)}")
        traceback.print_exc()
        return None
    finally:
        db.close()


def trigger_task_manually(task_id: int) -> Optional[TaskRun]:
    """
    手动触发任务执行
    """
    return run_task(task_id, triggered_manually=True)