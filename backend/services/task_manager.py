"""
任务管理器 - 管理异步流程执行任务

支持:
1. 创建任务
2. 更新任务状态
3. 追加任务日志
4. 查询任务状态和日志
5. 清理过期任务
"""

import uuid
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"      # 等待执行
    RUNNING = "running"      # 执行中
    COMPLETED = "completed"  # 执行成功
    FAILED = "failed"       # 执行失败
    CANCELLED = "cancelled" # 已取消


class Task:
    """任务对象"""
    
    def __init__(self, flow_data: Dict[str, Any], initial_vars: Dict[str, Any] = None):
        self.task_id: str = str(uuid.uuid4())
        self.flow_data: Dict[str, Any] = flow_data
        self.initial_vars: Dict[str, Any] = initial_vars or {}
        self.status: TaskStatus = TaskStatus.PENDING
        self.logs: List[Dict[str, Any]] = []
        self.result: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None
        self.created_at: datetime = datetime.now()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.websocket_connections: List[Any] = []  # WebSocket 连接列表
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "task_id": self.task_id,
            "status": self.status.value,
            "logs": self.logs,
            "result": self.result,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }
    
    def add_log(self, log_entry: Dict[str, Any]):
        """添加日志"""
        self.logs.append(log_entry)
    
    def set_running(self):
        """标记为执行中"""
        self.status = TaskStatus.RUNNING
        self.started_at = datetime.now()
    
    def set_completed(self, result: Dict[str, Any]):
        """标记为执行成功"""
        self.status = TaskStatus.COMPLETED
        self.result = result
        self.completed_at = datetime.now()
    
    def set_failed(self, error: str):
        """标记为执行失败"""
        self.status = TaskStatus.FAILED
        self.error = error
        self.completed_at = datetime.now()


class TaskManager:
    """任务管理器（单例）"""
    
    _instance = None
    _tasks: Dict[str, Task] = {}
    _max_age_hours: int = 24  # 任务最大保留时间（小时）
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def create_task(self, flow_data: Dict[str, Any], initial_vars: Dict[str, Any] = None) -> Task:
        """
        创建新任务
        
        Args:
            flow_data: 流程数据
            initial_vars: 初始变量
            
        Returns:
            Task: 新创建的任务
        """
        task = Task(flow_data, initial_vars)
        self._tasks[task.task_id] = task
        logger.info(f"✅ 任务已创建: {task.task_id}")
        return task
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """
        获取任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            Optional[Task]: 任务对象，不存在则返回 None
        """
        return self._tasks.get(task_id)
    
    def update_task_status(self, task_id: str, status: TaskStatus):
        """
        更新任务状态
        
        Args:
            task_id: 任务ID
            status: 新状态
        """
        task = self._tasks.get(task_id)
        if task:
            task.status = status
            if status == TaskStatus.RUNNING:
                task.started_at = datetime.now()
            elif status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
                task.completed_at = datetime.now()
            logger.info(f"📝 任务状态更新: {task_id} -> {status.value}")
    
    def append_log(self, task_id: str, log_entry: Dict[str, Any]):
        """
        追加日志
        
        Args:
            task_id: 任务ID
            log_entry: 日志条目
        """
        task = self._tasks.get(task_id)
        if task:
            task.add_log(log_entry)
    
    def set_result(self, task_id: str, result: Dict[str, Any]):
        """
        设置任务结果
        
        Args:
            task_id: 任务ID
            result: 执行结果
        """
        task = self._tasks.get(task_id)
        if task:
            task.set_completed(result)
    
    def set_error(self, task_id: str, error: str):
        """
        设置任务错误
        
        Args:
            task_id: 任务ID
            error: 错误信息
        """
        task = self._tasks.get(task_id)
        if task:
            task.set_failed(error)
    
    def cancel_task(self, task_id: str):
        """
        取消任务
        
        Args:
            task_id: 任务ID
        """
        task = self._tasks.get(task_id)
        if task and task.status in [TaskStatus.PENDING, TaskStatus.RUNNING]:
            task.status = TaskStatus.CANCELLED
            task.completed_at = datetime.now()
            logger.info(f"🚫 任务已取消: {task_id}")
    
    def delete_task(self, task_id: str):
        """
        删除任务
        
        Args:
            task_id: 任务ID
        """
        if task_id in self._tasks:
            del self._tasks[task_id]
            logger.info(f"🗑️ 任务已删除: {task_id}")
    
    def list_tasks(self) -> List[Dict[str, Any]]:
        """
        列出所有任务
        
        Returns:
            List[Dict]: 任务列表
        """
        return [task.to_dict() for task in self._tasks.values()]
    
    def cleanup_old_tasks(self):
        """
        清理过期任务
        """
        cutoff = datetime.now() - timedelta(hours=self._max_age_hours)
        to_delete = []
        
        for task_id, task in self._tasks.items():
            if task.created_at < cutoff:
                to_delete.append(task_id)
        
        for task_id in to_delete:
            self.delete_task(task_id)
        
        if to_delete:
            logger.info(f"🧹 已清理 {len(to_delete)} 个过期任务")
    
    def add_websocket(self, task_id: str, websocket):
        """
        添加 WebSocket 连接到任务
        
        Args:
            task_id: 任务ID
            websocket: WebSocket 连接
        """
        task = self._tasks.get(task_id)
        if task:
            task.websocket_connections.append(websocket)
            logger.debug(f"📡 WebSocket 已连接到任务: {task_id}")
    
    def remove_websocket(self, task_id: str, websocket):
        """
        移除 WebSocket 连接
        
        Args:
            task_id: 任务ID
            websocket: WebSocket 连接
        """
        task = self._tasks.get(task_id)
        if task and websocket in task.websocket_connections:
            task.websocket_connections.remove(websocket)
            logger.debug(f"📡 WebSocket 已从任务断开: {task_id}")
    
    async def broadcast_to_task(self, task_id: str, message: Dict[str, Any]):
        """
        向任务的所有 WebSocket 连接广播消息
        
        Args:
            task_id: 任务ID
            message: 消息内容
        """
        task = self._tasks.get(task_id)
        if not task:
            return
        
        disconnected = []
        for ws in task.websocket_connections:
            try:
                await ws.send_json(message)
            except Exception as e:
                logger.error(f"WebSocket 推送失败: {e}")
                disconnected.append(ws)
        
        # 清理断开的连接
        for ws in disconnected:
            task.websocket_connections.remove(ws)
    
    async def close_all_websockets(self):
        """
        关闭所有任务的 WebSocket 连接（用于优雅关闭）
        """
        total = sum(len(task.websocket_connections) for task in self._tasks.values())
        if total == 0:
            return
        
        logger.info(f"📡 正在关闭 {total} 个 WebSocket 连接...")
        for task in self._tasks.values():
            for ws in list(task.websocket_connections):
                try:
                    await ws.close(code=1001, reason="Server shutting down")
                except Exception:
                    pass
            task.websocket_connections.clear()
        logger.info(f"✓ 所有 WebSocket 连接已关闭")


# 全局任务管理器实例
task_manager = TaskManager()
