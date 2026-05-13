"""
节点注册表 - 使用装饰器模式实现插件架构

设计要点:
1. 节点的注册和发现
2. 统一的节点实例化
3. 节点元数据的管理（参数 Schema、描述等）
"""
from typing import Any, Dict, Type, List, Optional, Callable
from nodes.base import BaseNode
import logging
import inspect

logger = logging.getLogger(__name__)


class NodeRegistry:
    """
    节点注册表 - 单例模式
    
    使用方式:
        # 注册节点
        @NodeRegistry.register("browser_navigate")
        class BrowserNavigateNode(BaseNode):
            pass
        
        # 获取节点
        node_class = NodeRegistry.get("browser_navigate")
        node_instance = node_class()
    """
    
    _registry: Dict[str, Type[BaseNode]] = {}
    _instances: Dict[str, BaseNode] = {}
    _metadata: Dict[str, Dict[str, Any]] = {}
    
    @classmethod
    def register(
        cls,
        node_type: str,
        description: str = "",
        params_schema: Optional[Dict] = None
    ):
        """
        节点注册装饰器
        
        Args:
            node_type: 节点类型标识
            description: 节点描述
            params_schema: 参数 JSON Schema
            
        Usage:
            @NodeRegistry.register(
                "browser_navigate",
                description="浏览器导航",
                params_schema={...}
            )
            class BrowserNavigateNode(BaseNode):
                pass
        """
        def wrapper(node_class: Type[BaseNode]):
            # 注册节点类
            cls._registry[node_type] = node_class
            
            # 存储元数据
            cls._metadata[node_type] = {
                "type": node_type,
                "class_name": node_class.__name__,
                "description": description or node_class.__doc__ or "",
                "params_schema": params_schema or {},
                "module": node_class.__module__,
            }
            
            # 设置 node_type 类属性
            node_class.node_type = node_type
            
            logger.info(f"✓ 注册节点: {node_type} -> {node_class.__name__}")
            
            return node_class
        return wrapper
    
    @classmethod
    def get(cls, node_type: str) -> Optional[Type[BaseNode]]:
        """
        获取节点类
        
        Args:
            node_type: 节点类型标识
            
        Returns:
            节点类，如果未找到返回 None
        """
        return cls._registry.get(node_type)
    
    @classmethod
    def get_instance(cls, node_type: str) -> Optional[BaseNode]:
        """
        获取节点实例（单例）
        
        Args:
            node_type: 节点类型标识
            
        Returns:
            节点实例
        """
        if node_type not in cls._instances:
            node_class = cls.get(node_type)
            if node_class:
                cls._instances[node_type] = node_class()
        
        return cls._instances.get(node_type)
    
    @classmethod
    def list_nodes(cls) -> List[Dict[str, Any]]:
        """
        列出所有已注册的节点
        
        Returns:
            节点元数据列表
        """
        return [
            {
                "type": node_type,
                "description": metadata["description"],
                "params_schema": metadata["params_schema"],
                "class_name": metadata["class_name"],
            }
            for node_type, metadata in cls._metadata.items()
        ]
    
    @classmethod
    def get_metadata(cls, node_type: str) -> Optional[Dict[str, Any]]:
        """
        获取节点元数据
        
        Args:
            node_type: 节点类型标识
            
        Returns:
            节点元数据
        """
        return cls._metadata.get(node_type)
    
    @classmethod
    def has_node(cls, node_type: str) -> bool:
        """
        检查节点是否已注册
        
        Args:
            node_type: 节点类型标识
            
        Returns:
            是否已注册
        """
        return node_type in cls._registry
    
    @classmethod
    def unregister(cls, node_type: str):
        """
        取消注册节点（主要用于测试）
        
        Args:
            node_type: 节点类型标识
        """
        cls._registry.pop(node_type, None)
        cls._metadata.pop(node_type, None)
        cls._instances.pop(node_type, None)
        logger.info(f"✗ 取消注册节点: {node_type}")


# ==================== 便捷函数 ====================

def register_node(
    node_type: str,
    description: str = "",
    params_schema: Optional[Dict] = None
):
    """
    便捷的节点注册函数
    
    Usage:
        @register_node("browser_click", "浏览器点击")
        class BrowserClickNode(BaseNode):
            pass
    """
    return NodeRegistry.register(node_type, description, params_schema)


def get_node_handler(node_type: str) -> Optional[BaseNode]:
    """
    获取节点处理器实例
    
    Args:
        node_type: 节点类型标识
        
    Returns:
        节点实例
    """
    return NodeRegistry.get_instance(node_type)


# ==================== 自动导入机制 ====================

def autodiscover_nodes(base_package: str = "nodes"):
    """
    自动发现并导入节点模块
    
    这个函数会扫描 nodes 目录下的所有模块，
    自动导入包含 @NodeRegistry.register 装饰器的类。
    
    Args:
        base_package: 节点模块的基础包名
    """
    import os
    import importlib
    
    # 获取 nodes 目录路径
    nodes_dir = os.path.join(os.path.dirname(__file__))
    
    # 遍历所有 Python 文件
    for filename in os.listdir(nodes_dir):
        if filename.endswith(".py") and filename != "__init__.py":
            module_name = filename[:-3]  # 去掉 .py
            try:
                importlib.import_module(f"{base_package}.{module_name}")
                logger.debug(f"✓ 导入节点模块: {module_name}")
            except Exception as e:
                logger.error(f"✗ 导入节点模块失败 {module_name}: {e}")


# 导出
__all__ = [
    "NodeRegistry",
    "register_node",
    "get_node_handler",
    "autodiscover_nodes",
]
