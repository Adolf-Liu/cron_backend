# Python 后台定时任务管理系统

基于 FastAPI + SQLite + APScheduler 的后台定时任务管理系统，支持任务的 CRUD、启停、手动触发、执行历史查看等功能。

## 功能特性

- ✅ **任务 CRUD**：创建、读取、更新、删除任务
- ✅ **任务启停**：启动/停止任务调度
- ✅ **手动触发**：立即执行任务
- ✅ **执行历史**：查看任务执行记录
- ✅ **执行详情**：查看每次执行的详细信息
- ✅ **Cron 调度**：支持标准 cron 表达式和时区
- ✅ **Cron 校验**：验证 cron 表达式并显示未来 5 次触发时间
- ✅ **防重入**：同一任务同时只允许一个运行实例
- ✅ **状态追踪**：queued/running/succeeded/failed/skipped 状态流转
- ✅ **前端界面**：简洁美观的 Web 管理界面

## 项目结构

```
cron_backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI 应用入口
│   ├── database.py          # 数据库配置
│   ├── models.py            # SQLAlchemy 模型
│   ├── schemas.py           # Pydantic 模型
│   ├── crud.py              # CRUD 操作
│   ├── scheduler.py         # APScheduler 调度器
│   ├── executor.py          # 任务执行逻辑
│   └── routers/
│       ├── __init__.py
│       ├── tasks.py         # 任务 API
│       └── cron.py          # cron 校验 API
├── frontend/
│   └── index.html           # 前端页面
├── requirements.txt
└── README.md
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动服务

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. 访问应用

- **前端界面**：http://localhost:8000/
- **API 文档**：http://localhost:8000/docs
- **健康检查**：http://localhost:8000/api/health

## API 接口

### 任务管理

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/tasks` | 获取任务列表 |
| POST | `/api/tasks` | 创建任务 |
| GET | `/api/tasks/{task_id}` | 获取任务详情 |
| PUT | `/api/tasks/{task_id}` | 更新任务 |
| DELETE | `/api/tasks/{task_id}` | 删除任务 |
| POST | `/api/tasks/{task_id}/start` | 启动任务 |
| POST | `/api/tasks/{task_id}/stop` | 停止任务 |
| POST | `/api/tasks/{task_id}/trigger` | 手动触发任务 |
| GET | `/api/tasks/{task_id}/runs` | 获取任务执行历史 |

### 执行记录

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/tasks/runs` | 获取所有执行历史 |
| GET | `/api/tasks/runs/{run_id}` | 获取执行详情 |

### Cron 校验

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/cron/validate` | 校验 cron 表达式 |

## 数据模型

### Task（任务）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 任务 ID |
| name | str | 任务名称 |
| description | str | 任务描述 |
| cron_expr | str | Cron 表达式 |
| timezone | str | 时区（默认 Asia/Shanghai） |
| payload | str | JSON 格式的任务参数 |
| is_active | bool | 是否启用 |
| created_at | datetime | 创建时间 |
| updated_at | datetime | 更新时间 |

### TaskRun（执行记录）

| 字段 | 类型 | 说明 |
|------|------|------|
| id | int | 执行 ID |
| task_id | int | 关联的任务 ID |
| status | str | 状态（queued/running/succeeded/failed/skipped） |
| input_snapshot | str | 执行时的输入快照 |
| result | str | 执行结果 |
| error | str | 错误信息 |
| started_at | datetime | 开始时间 |
| finished_at | datetime | 结束时间 |
| duration_ms | int | 执行耗时（毫秒） |
| created_at | datetime | 创建时间 |

## Payload 格式

任务的 `payload` 字段为 JSON 字符串，包含以下字段：

```json
{
  "graph_name": "my_graph",
  "input": {
    "key": "value"
  },
  "config": {
    "thread_id": "thread-123"
  }
}
```

- `graph_name`：LangGraph 图名称
- `input`：输入数据
- `config`：配置信息

## Cron 表达式

支持标准 5 字段 cron 表达式：

```
┌───────────── 分钟 (0 - 59)
│ ┌───────────── 小时 (0 - 23)
│ │ ┌───────────── 日期 (1 - 31)
│ │ │ ┌───────────── 月份 (1 - 12)
│ │ │ │ ┌───────────── 星期几 (0 - 6，0 为周日)
│ │ │ │ │
* * * * *
```

示例：
- `*/5 * * * *` - 每 5 分钟
- `0 9 * * *` - 每天 9:00
- `0 9 * * 1` - 每周一 9:00
- `0 0 1 * *` - 每月 1 日 0:00

## 防重入机制

当触发任务执行时，系统会检查该任务是否有正在运行的实例：

- 如果没有运行中的实例，正常执行
- 如果已有运行中的实例，创建一条 `status=skipped` 的记录，并记录跳过原因

## 执行状态流转

```
queued → running → succeeded
                  ↘ failed
                  
skipped（防重入跳过）
```

## 集成 LangGraph

当前代码中使用模拟数据执行任务。要集成真实的 LangGraph，修改 `app/executor.py`：

```python
from langgraph_sdk import get_client

async def execute_langgraph_task(graph_name: str, input_data: dict, config: dict) -> dict:
    client = get_client(url="http://localhost:8123")
    
    result = await client.runs.create(
        thread_id=config.get("thread_id"),
        assistant_id=graph_name,
        input=input_data
    )
    
    return result
```

## 开发说明

### 数据库

使用 SQLite 数据库，文件位于项目根目录 `tasks.db`。首次启动时自动创建表结构。

### 调度器

使用 APScheduler 的 BackgroundScheduler，任务存储在 `jobs_tasks.db` 文件中。

### 前端

前端为单页面应用，使用原生 JavaScript 实现，无需构建工具。

## 许可证

MIT License