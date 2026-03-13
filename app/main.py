"""
FastAPI 主应用入口
Python 后台定时任务管理系统
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from app.database import init_db
from app.scheduler import scheduler
from app.routers import tasks, cron


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    print("Starting up...")
    init_db()
    scheduler.start()
    
    yield
    
    # 关闭时
    print("Shutting down...")
    scheduler.shutdown()


# 创建 FastAPI 应用
app = FastAPI(
    title="定时任务管理系统",
    description="基于 FastAPI + SQLite + APScheduler 的后台定时任务管理系统",
    version="1.0.0",
    lifespan=lifespan
)

# 注册路由
app.include_router(tasks.router)
app.include_router(cron.router)

# 静态文件目录
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")


@app.get("/", summary="前端页面")
async def root():
    """返回前端页面"""
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "Frontend not found. Please create frontend/index.html"}


@app.get("/api/health", summary="健康检查")
async def health_check():
    """健康检查接口"""
    return {"status": "healthy"}


# 挂载静态文件（如果存在）
if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8080, reload=True)
