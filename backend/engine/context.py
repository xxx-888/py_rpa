"""
流程上下文 - 贯穿整个执行生命周期

设计要点:
1. 变量作用域管理
2. 日志队列（支持异步）
3. 执行状态跟踪
4. 模板渲染
"""
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List, AsyncGenerator
import asyncio
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class FlowContext:
    """
    流程执行上下文
    
    这个类在流程执行的整个生命周期中存在，
    所有节点通过它共享状态和通信。
    
    属性:
        flow_id: 流程唯一标识
        execution_id: 执行实例 ID
        variables: 变量字典
        log_queue: 异步日志队列
        start_time: 执行开始时间
        metadata: 额外元数据
        log_handler: 日志处理器回调函数（用于实时推送）
    """
    
    flow_id: str
    execution_id: str = ""
    variables: Dict[str, Any] = field(default_factory=dict)
    log_queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    start_time: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    _ws_connections: List[Any] = field(default_factory=list)
    log_handler: Optional[callable] = None  # 日志处理器回调
    
    def __post_init__(self):
        """初始化后处理"""
        if not self.execution_id:
            import uuid
            self.execution_id = str(uuid.uuid4())
    
    async def log(
        self,
        message: str,
        level: str = "INFO",
        data: Optional[Dict] = None
    ):
        """
        记录日志（异步）
        
        日志会:
        1. 存入 log_queue（供后端查询）
        2. 通过 WebSocket 实时推送到前端
        3. 写入 Python logger（供后端查看）
        
        Args:
            message: 日志消息
            level: 日志级别 (DEBUG, INFO, WARNING, ERROR)
            data: 额外数据
        """
        log_entry = {
            "execution_id": self.execution_id,
            "flow_id": self.flow_id,
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "message": message,
            "data": data or {},
        }
        
        # 1. 存入队列
        await self.log_queue.put(log_entry)
        
        # 1.5. 调用自定义日志处理器（用于实时推送）
        if self.log_handler:
            try:
                self.log_handler(log_entry)
            except Exception as e:
                logger.error(f"日志处理器调用失败: {e}")
        
        # 2. 推送到 WebSocket（如果有连接）
        if self._ws_connections:
            for ws in self._ws_connections:
                try:
                    await ws.send_json(log_entry)
                except Exception as e:
                    logger.error(f"WebSocket 推送失败: {e}")
        
        # 3. 写入 Python logger
        log_message = f"[Flow {self.flow_id}] {message}"
        if level == "DEBUG":
            logger.debug(log_message)
        elif level == "INFO":
            logger.info(log_message)
        elif level == "WARNING":
            logger.warning(log_message)
        elif level == "ERROR":
            logger.error(log_message)
    
    def get_variable(self, name: str, default: Any = None) -> Any:
        """
        获取变量
        
        Args:
            name: 变量名
            default: 默认值
            
        Returns:
            变量值
        """
        return self.variables.get(name, default)
    
    def set_variable(self, name: str, value: Any):
        """
        设置变量
        
        Args:
            name: 变量名
            value: 变量值
        """
        self.variables[name] = value
        logger.debug(f"变量更新: {name} = {value}")
    
    def render_template(self, template: Any) -> Any:
        """
        渲染模板（替换 {{变量名}} 或 {{变量名.属性}}）
        
        Args:
            template: 模板（可以是字符串、字典或列表）
            
        Returns:
            渲染后的值
            
        Examples:
            {{name}} -> 替换变量 name 的值
            {{img_flag.path}} -> 替换 img_flag["path"] 的值
            {{list.0}} -> 替换 list[0] 的值
        """
        import re
        
        if isinstance(template, str):
            # 字符串模板（支持变量名.属性 语法）
            pattern = r"\{\{([\w\.]+)\}\}"
            
            def replace(match):
                var_path = match.group(1)  # 可能是 "var" 或 "var.field"
                parts = var_path.split(".")
                
                # 获取根变量
                value = self.variables.get(parts[0], "")
                
                # 遍历属性路径
                for part in parts[1:]:
                    if isinstance(value, dict):
                        value = value.get(part, "")
                    elif isinstance(value, list) and part.isdigit():
                        index = int(part)
                        value = value[index] if 0 <= index < len(value) else ""
                    else:
                        value = ""
                        break
                
                return str(value) if value is not None else ""
            
            return re.sub(pattern, replace, template)
        
        elif isinstance(template, dict):
            # 字典模板
            return {k: self.render_template(v) for k, v in template.items()}
        
        elif isinstance(template, list):
            # 列表模板
            return [self.render_template(item) for item in template]
        
        else:
            # 其他类型，直接返回
            return template
    
    def get_logs(self, max_logs: int = 100) -> List[Dict]:
        """
        获取日志（同步，从队列中立即取出所有可用的）
        
        Args:
            max_logs: 最大日志条数
            
        Returns:
            日志列表
        """
        logs = []
        while not self.log_queue.empty() and len(logs) < max_logs:
            try:
                log = self.log_queue.get_nowait()
                logs.append(log)
            except asyncio.QueueEmpty:
                break
        
        return logs
    
    def add_ws_connection(self, websocket):
        """
        添加 WebSocket 连接
        
        Args:
            websocket: WebSocket 连接
        """
        self._ws_connections.append(websocket)
    
    def remove_ws_connection(self, websocket):
        """
        移除 WebSocket 连接
        
        Args:
            websocket: WebSocket 连接
        """
        if websocket in self._ws_connections:
            self._ws_connections.remove(websocket)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        转换为字典
        
        Returns:
            上下文字典表示
        """
        return {
            "flow_id": self.flow_id,
            "execution_id": self.execution_id,
            "variables": self.variables,
            "start_time": self.start_time.isoformat(),
            "metadata": self.metadata,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'FlowContext':
        """
        从字典创建
        
        Args:
            data: 字典数据
            
        Returns:
            FlowContext 实例
        """
        return cls(
            flow_id=data["flow_id"],
            execution_id=data.get("execution_id", ""),
            variables=data.get("variables", {}),
            metadata=data.get("metadata", {}),
        )
