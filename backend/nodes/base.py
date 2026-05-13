"""
节点基类 - 所有原子操作节点的抽象基类
设计模式: 模板方法 + 注册表模式
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class BaseNode(ABC):
    """
    节点基类
    
    所有原子操作节点必须继承此类并实现 execute 方法。
    这确保了所有节点具有统一的接口和行为。
    
    设计要点:
    1. 异步执行 - 支持 IO 密集型操作
    2. 上下文传递 - 通过 FlowContext 共享状态
    3. 统一返回格式 - 便于引擎处理
    """
    
    node_type: str = ""  # 节点类型标识，子类必须设置
    description: str = ""  # 节点描述，用于前端展示
    params_schema: Dict[str, Any] = {}  # 参数 JSON Schema 定义
    
    def __init__(self):
        """初始化节点"""
        if not self.node_type:
            raise ValueError(f"节点类 {self.__class__.__name__} 必须设置 node_type")
    
    @abstractmethod
    async def execute(
        self,
        params: Dict[str, Any],
        context: 'FlowContext'
    ) -> Dict[str, Any]:
        """
        执行节点 - 子类必须实现
        
        Args:
            params: 节点参数（已通过模板渲染）
            context: 流程执行上下文
            
        Returns:
            dict: {
                "status": "success" | "error",
                "output": any,  # 输出数据，会写入 context.variables[output_var]
                "error": str,   # 错误信息（如果有）
            }
            
        Examples:
            # 浏览器导航节点
            return {
                "status": "success",
                "output": {"url": "https://example.com", "title": "Example"}
            }
            
            # AI 推理节点
            return {
                "status": "success", 
                "output": "这是 AI 生成的文本"
            }
        """
        pass
    
    def validate_params(self, params: Dict[str, Any]) -> tuple[bool, str]:
        """
        参数校验 - 子类可以覆盖
        
        Args:
            params: 待校验的参数
            
        Returns:
            (is_valid, error_message)
        """
        # 默认实现：检查必填参数
        schema = self.params_schema
        required = schema.get("required", [])
        
        for param_name in required:
            if param_name not in params or params[param_name] is None:
                return False, f"缺少必填参数: {param_name}"
        
        return True, ""
    
    async def pre_execute(
        self,
        params: Dict[str, Any],
        context: 'FlowContext'
    ):
        """
        执行前钩子 - 子类可以覆盖
        
        用于:
        - 参数二次处理
        - 资源初始化
        - 权限检查
        """
        logger.debug(f"节点 {self.node_type} 准备执行")
    
    async def post_execute(
        self,
        params: Dict[str, Any],
        context: 'FlowContext',
        result: Dict[str, Any]
    ):
        """
        执行后钩子 - 子类可以覆盖
        
        用于:
        - 资源清理
        - 结果后处理
        - 日志记录
        """
        logger.debug(f"节点 {self.node_type} 执行完成: {result.get('status')}")
    
    def __repr__(self):
        return f"<{self.__class__.__name__}(type={self.node_type})>"
