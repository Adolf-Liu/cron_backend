"""
Cron 校验 API 路由
"""
from fastapi import APIRouter, HTTPException
from croniter import croniter
import pytz
from datetime import datetime

from app.schemas import CronValidateRequest, CronValidateResponse

router = APIRouter(prefix="/api/cron", tags=["cron"])


@router.post("/validate", response_model=CronValidateResponse, summary="校验 Cron 表达式")
def validate_cron(request: CronValidateRequest):
    """
    校验 cron 表达式是否有效，并返回未来 5 次触发时间
    
    Args:
        request: 包含 cron_expr 和 timezone 的请求体
    
    Returns:
        valid: 是否有效
        next_runs: 未来 5 次触发时间列表（ISO 格式）
        error: 错误信息（如果有）
    """
    try:
        # 验证时区
        try:
            tz = pytz.timezone(request.timezone)
        except pytz.exceptions.UnknownTimeZoneError:
            return CronValidateResponse(
                valid=False,
                error=f"Unknown timezone: {request.timezone}"
            )
        
        # 创建 croniter 对象
        cron = croniter(request.cron_expr, datetime.now(tz))
        
        # 获取未来 5 次触发时间
        next_runs = []
        for _ in range(5):
            next_time = cron.get_next(datetime)
            next_runs.append(next_time.isoformat())
        
        return CronValidateResponse(
            valid=True,
            next_runs=next_runs
        )
        
    except (ValueError, KeyError) as e:
        return CronValidateResponse(
            valid=False,
            error=f"Invalid cron expression: {str(e)}"
        )
    except Exception as e:
        return CronValidateResponse(
            valid=False,
            error=f"Error validating cron: {str(e)}"
        )