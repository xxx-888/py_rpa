"""
RPA 执行引擎 - 后端主包

这是整个后端服务的入口包。
"""

__version__ = "1.0.0"
__author__ = "RPA Dev Team"

# 导入主要组件
from engine.scheduler import Scheduler
from nodes.registry import NodeRegistry, autodiscover_nodes

__all__ = [
    "Scheduler",
    "NodeRegistry", 
    "autodiscover_nodes",
]
