"""
流程解析器 - 将 JSON 流程定义转换为可执行图

设计要点:
1. 解析 nodes 和 edges
2. 构建邻接表（执行图）
3. 验证流程合法性
4. 拓扑排序（用于检测循环）
"""
from typing import Dict, List, Any, Optional, Set, Tuple
from pydantic import BaseModel, Field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class NodeType(str, Enum):
    """节点类型枚举"""
    START = "start"
    END = "end"
    BROWSER = "browser"
    DOCUMENT = "document"
    SYSTEM = "system"
    AI = "ai"
    CONTROL = "control"
    TRIGGER = "trigger"


class NodeDefinition(BaseModel):
    """节点定义模型"""
    id: str
    type: str
    data: Dict[str, Any] = Field(default_factory=dict)
    position: Optional[Dict[str, float]] = None
    next: List[str] = Field(default_factory=list)  # 下一个节点 ID 列表


class EdgeDefinition(BaseModel):
    """边定义模型"""
    id: str
    source: str
    target: str
    sourceHandle: Optional[str] = None
    targetHandle: Optional[str] = None


class FlowDefinition(BaseModel):
    """流程定义模型"""
    nodes: List[NodeDefinition]
    edges: List[EdgeDefinition]
    name: Optional[str] = "Untitled Flow"
    description: Optional[str] = ""


class FlowParseError(Exception):
    """流程解析错误"""
    pass


class CycleDetectedError(FlowParseError):
    """检测到循环依赖"""
    pass


class FlowParser:
    """
    流程解析器
    
    职责:
    1. 解析流程 JSON
    2. 构建执行图（邻接表）
    3. 验证流程合法性
    4. 拓扑排序
    """
    
    def __init__(self, flow_data: Dict[str, Any]):
        """
        初始化解析器
        
        Args:
            flow_data: 流程 JSON 数据
        """
        self.flow_data = flow_data
        self.flow = FlowDefinition(**flow_data)
        self.node_map: Dict[str, NodeDefinition] = {}
        self.adjacency_list: Dict[str, List[str]] = {}
        
    def parse(self) -> FlowDefinition:
        """
        解析流程
        
        Returns:
            解析后的流程定义
            
        Raises:
            FlowParseError: 解析失败
        """
        logger.info(f"开始解析流程: {self.flow.name}")
        
        # 1. 构建节点映射
        self._build_node_map()
        
        # 2. 构建邻接表
        self._build_adjacency_list()
        
        # 3. 验证流程
        self._validate()
        
        # 4. 检测循环（警告，但不阻止执行）
        try:
            self._detect_cycles()
        except CycleDetectedError as e:
            logger.warning(f"流程包含循环: {e}")
        
        logger.info(f"✓ 流程解析成功，共 {len(self.flow.nodes)} 个节点")
        
        return self.flow
    
    def get_execution_graph(self) -> Dict[str, Any]:
        """
        获取执行图
        
        Returns:
            {
                "node_map": {node_id: NodeDefinition},
                "adjacency_list": {node_id: [next_node_id, ...]},
                "start_nodes": [node_id, ...],
                "end_nodes": [node_id, ...],
            }
        """
        return {
            "node_map": self.node_map,
            "adjacency_list": self.adjacency_list,
            "start_nodes": self._find_nodes_by_type("control_start"),
            "end_nodes": self._find_nodes_by_type("control_end"),
        }
    
    def get_topological_order(self) -> List[str]:
        """
        获取拓扑排序（用于串行执行）
        
        Returns:
            节点 ID 列表（按执行顺序）
            
        Raises:
            CycleDetectedError: 如果流程有循环
        """
        # Kahn's Algorithm
        in_degree = {node_id: 0 for node_id in self.node_map}
        
        # 计算入度
        for node_id, neighbors in self.adjacency_list.items():
            for neighbor in neighbors:
                if neighbor in in_degree:
                    in_degree[neighbor] += 1
        
        # 找到入度为 0 的节点
        queue = [node_id for node_id, deg in in_degree.items() if deg == 0]
        topo_order = []
        
        while queue:
            node_id = queue.pop(0)
            topo_order.append(node_id)
            
            # 减少邻居的入度
            if node_id in self.adjacency_list:
                for neighbor in self.adjacency_list[node_id]:
                    in_degree[neighbor] -= 1
                    if in_degree[neighbor] == 0:
                        queue.append(neighbor)
        
        # 检查是否有循环
        if len(topo_order) != len(self.node_map):
            raise CycleDetectedError("流程包含循环依赖，无法拓扑排序")
        
        return topo_order
    
    def _build_node_map(self):
        """构建节点 ID -> 节点定义的映射"""
        self.node_map = {node.id: node for node in self.flow.nodes}
        logger.debug(f"构建节点映射: {len(self.node_map)} 个节点")
    
    def _build_adjacency_list(self):
        """
        构建邻接表
        
        设计决策:
        - 优先使用节点 data.next 字段（如果存在）
        - 否则使用 edges 构建
        """
        self.adjacency_list = {}
        
        # 1. 先使用 edges 构建基础邻接表
        for edge in self.flow.edges:
            if edge.source not in self.adjacency_list:
                self.adjacency_list[edge.source] = []
            self.adjacency_list[edge.source].append(edge.target)
        
        # 2. 如果节点有 next 字段，覆盖 edges
        for node in self.flow.nodes:
            if node.next:
                self.adjacency_list[node.id] = node.next
                logger.debug(f"节点 {node.id} 使用 next 字段: {node.next}")
        
        logger.debug(f"构建邻接表: {len(self.adjacency_list)} 个节点有后继")
    
    def _validate(self):
        """
        验证流程合法性
        
        Raises:
            FlowParseError: 验证失败
        """
        errors = []
        
        # 1. 检查是否有 START 节点
        start_nodes = self._find_nodes_by_type("control_start")
        if not start_nodes:
            errors.append("流程必须包含 START 节点（control_start 类型）")
        elif len(start_nodes) > 1:
            errors.append(f"流程只能有一个 START 节点，当前有 {len(start_nodes)} 个")
        
        # 2. 检查是否有 END 节点
        end_nodes = self._find_nodes_by_type("control_end")
        if not end_nodes:
            errors.append("流程必须包含 END 节点（control_end 类型）")
        
        # 3. 检查所有边的节点是否存在
        for edge in self.flow.edges:
            if edge.source not in self.node_map:
                errors.append(f"边 {edge.id} 的源节点 {edge.source} 不存在")
            if edge.target not in self.node_map:
                errors.append(f"边 {edge.id} 的目标节点 {edge.target} 不存在")
        
        # 4. 检查是否有孤立节点（可选）
        for node_id in self.node_map:
            if node_id not in self.adjacency_list and not node_id.endswith("_end"):
                logger.warning(f"节点 {node_id} 没有后继（可能是孤立节点）")
        
        if errors:
            error_msg = "流程验证失败:\n" + "\n".join(f"  - {e}" for e in errors)
            raise FlowParseError(error_msg)
        
        logger.info("✓ 流程验证通过")
    
    def _detect_cycles(self) -> List[str]:
        """
        检测循环（使用 DFS）
        
        Returns:
            循环路径（如果有的话）
            
        Raises:
            CycleDetectedError: 检测到循环
        """
        WHITE, GRAY, BLACK = 0, 1, 2
        color = {node_id: WHITE for node_id in self.node_map}
        path = []
        
        def dfs(node_id: str) -> bool:
            color[node_id] = GRAY
            path.append(node_id)
            
            if node_id in self.adjacency_list:
                for neighbor in self.adjacency_list[node_id]:
                    if color[neighbor] == GRAY:
                        # 找到循环
                        cycle_start = path.index(neighbor)
                        cycle = path[cycle_start:] + [neighbor]
                        raise CycleDetectedError(f"检测到循环: {' -> '.join(cycle)}")
                    elif color[neighbor] == WHITE:
                        if dfs(neighbor):
                            return True
            
            path.pop()
            color[node_id] = BLACK
            return False
        
        for node_id in self.node_map:
            if color[node_id] == WHITE:
                try:
                    dfs(node_id)
                except CycleDetectedError:
                    raise
        
        return []
    
    def _find_nodes_by_type(self, node_type: str) -> List[str]:
        """
        根据类型查找节点
        
        Args:
            node_type: 节点类型
            
        Returns:
            节点 ID 列表
        """
        return [
            node.id for node in self.flow.nodes
            if node.type == node_type
        ]
