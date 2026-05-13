"""
节点模块包 - 包含所有 RPA 节点定义

此包使用自动发现机制注册节点，无需手动导入。
只需在 nodes/ 目录下创建新的 Python 文件，
并使用 @NodeRegistry.register 装饰器注册节点即可。
"""

# 导出注册表和便捷函数
from .registry import NodeRegistry, register_node, get_node_handler, autodiscover_nodes

__all__ = [
    "NodeRegistry",
    "register_node", 
    "get_node_handler",
    "autodiscover_nodes",
]
