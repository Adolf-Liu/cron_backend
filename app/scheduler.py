"""
APScheduler 调度器模块
负责管理定时任务的调度
"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
import pytz
from typing import Optional
import logging
import os

from app.database import SessionLocal, DATABASE_URL, BASE_DIR
from app import crud
from app.executor import run_task

# 配置日志
logging.basicConfig()
logging.getLogger('apscheduler').setLevel(logging.INFO)

logger = logging.getLogger(__name__)


class TaskScheduler:
    """任务调度器"""
    
    def __init__(self):
        # 配置 jobstore 和 executor - 使用绝对路径
        jobs_db_path = os.path.join(BASE_DIR, 'jobs.db')
        jobstores = {
            'default': SQLAlchemyJobStore(url=f'sqlite:///{jobs_db_path}')
        }
        executors = {
            'default': ThreadPoolExecutor(20)
        }
        
        self.scheduler = BackgroundScheduler(
            jobstores=jobstores,
            executors=executors,
            timezone=pytz.timezone('Asia/Shanghai')
        )
        self._started = False
    
    def start(self):
        """启动调度器"""
        if not self._started:
            self.scheduler.start()
            self._started = True
            logger.info("Scheduler started")
            
            # 加载所有已启用的任务
            self.reload_all_jobs()
    
    def shutdown(self, wait: bool = True):
        """关闭调度器"""
        if self._started:
            self.scheduler.shutdown(wait=wait)
            self._started = False
            logger.info("Scheduler shutdown")
    
    def add_job(self, task_id: int, cron_expr: str, timezone: str = "Asia/Shanghai") -> bool:
        """
        添加任务到调度器
        
        Args:
            task_id: 任务 ID
            cron_expr: cron 表达式
            timezone: 时区
        
        Returns:
            是否成功
        """
        try:
            # 解析 cron 表达式
            trigger = CronTrigger.from_crontab(cron_expr, timezone=pytz.timezone(timezone))
            
            # 添加任务
            self.scheduler.add_job(
                func=run_task,
                trigger=trigger,
                id=str(task_id),
                args=[task_id],
                name=f"task_{task_id}",
                replace_existing=True
            )
            
            logger.info(f"Job added: task_id={task_id}, cron='{cron_expr}', tz='{timezone}'")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add job: task_id={task_id}, error={str(e)}")
            return False
    
    def remove_job(self, task_id: int) -> bool:
        """
        从调度器移除任务
        
        Args:
            task_id: 任务 ID
        
        Returns:
            是否成功
        """
        try:
            self.scheduler.remove_job(str(task_id))
            logger.info(f"Job removed: task_id={task_id}")
            return True
            
        except Exception as e:
            # 任务可能不存在
            logger.warning(f"Failed to remove job: task_id={task_id}, error={str(e)}")
            return False
    
    def update_job(self, task_id: int, cron_expr: str, timezone: str = "Asia/Shanghai") -> bool:
        """
        更新任务的调度配置
        
        Args:
            task_id: 任务 ID
            cron_expr: cron 表达式
            timezone: 时区
        
        Returns:
            是否成功
        """
        # 先移除再添加
        self.remove_job(task_id)
        return self.add_job(task_id, cron_expr, timezone)
    
    def pause_job(self, task_id: int) -> bool:
        """
        暂停任务
        
        Args:
            task_id: 任务 ID
        
        Returns:
            是否成功
        """
        try:
            self.scheduler.pause_job(str(task_id))
            logger.info(f"Job paused: task_id={task_id}")
            return True
            
        except Exception as e:
            logger.warning(f"Failed to pause job: task_id={task_id}, error={str(e)}")
            return False
    
    def resume_job(self, task_id: int) -> bool:
        """
        恢复任务
        
        Args:
            task_id: 任务 ID
        
        Returns:
            是否成功
        """
        try:
            self.scheduler.resume_job(str(task_id))
            logger.info(f"Job resumed: task_id={task_id}")
            return True
            
        except Exception as e:
            logger.warning(f"Failed to resume job: task_id={task_id}, error={str(e)}")
            return False
    
    def reload_all_jobs(self):
        """重新加载所有已启用的任务"""
        db = SessionLocal()
        try:
            # 获取所有已启用的任务
            _, tasks = crud.get_tasks(db, limit=1000, is_active=True)
            
            for task in tasks:
                self.add_job(task.id, task.cron_expr, task.timezone)
                
            logger.info(f"Reloaded {len(tasks)} active jobs")
            
        except Exception as e:
            logger.error(f"Failed to reload jobs: {str(e)}")
        finally:
            db.close()
    
    def get_job_info(self, task_id: int) -> Optional[dict]:
        """
        获取任务调度信息
        
        Args:
            task_id: 任务 ID
        
        Returns:
            任务信息字典或 None
        """
        job = self.scheduler.get_job(str(task_id))
        if job:
            return {
                "id": job.id,
                "name": job.name,
                "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger)
            }
        return None


# 全局调度器实例
scheduler = TaskScheduler()