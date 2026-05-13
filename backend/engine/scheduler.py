"""
执行引擎 - 调度器

这是整个系统的核心组件，负责:
1. 流程的解析和验证
2. 节点的调度执行
3. 上下文管理
4. 错误处理和重试
5. 实时日志推送

设计要点:
- 异步执行（支持 IO 密集型操作）
- 支持条件分支和循环
- 统一的错误处理
- 可扩展的节点注册机制
"""
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import logging
import traceback
from datetime import datetime

from engine.parser import FlowParser, FlowParseError
from engine.context import FlowContext
from nodes.registry import NodeRegistry

logger = logging.getLogger(__name__)


class ExecutionStatus(str, Enum):
    """执行状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class ExecutionResult:
    """执行结果"""
    status: str
    message: str
    execution_id: str = ""
    logs: List[Dict] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


class Scheduler:
    """
    流程调度器
    
    职责:
    1. 接收流程定义
    2. 解析并验证
    3. 按序执行节点
    4. 处理分支和循环
    5. 管理上下文和变量
    6. 推送实时日志
    """
    
    def __init__(self):
        """初始化调度器"""
        self.registry = NodeRegistry()
        self.active_executions: Dict[str, FlowContext] = {}
        
    async def execute(
        self,
        flow_data: Dict[str, Any],
        initial_vars: Optional[Dict[str, Any]] = None,
        ws_connections: Optional[List[Any]] = None,
        log_handler: Optional[callable] = None
    ) -> ExecutionResult:
        """
        执行流程 - 主入口
        
        Args:
            flow_data: 流程定义 JSON
            initial_vars: 初始变量
            ws_connections: WebSocket 连接列表（用于实时推送）
            log_handler: 日志处理器回调函数（用于实时推送）
            
        Returns:
            ExecutionResult 执行结果
        """
        execution_id = ""  # 在执行器内部生成
        
        try:
            # 1. 解析流程
            logger.info("=" * 60)
            logger.info("开始执行流程")
            logger.info("=" * 60)
            
            parser = FlowParser(flow_data)
            flow = parser.parse()
            execution_graph = parser.get_execution_graph()
            
            logger.info(f"✓ 流程解析成功: {flow.name}")
            logger.info(f"  共 {len(flow.nodes)} 个节点")
            
            # 2. 初始化上下文
            flow_name = flow.name or flow_data.get("name", "unknown")
            context = FlowContext(
                flow_id=flow_name,  # 使用流程名称作为 flow_id
                variables=initial_vars or {},
                metadata={
                    "flow_name": flow.name,
                    "flow_description": flow.description,
                    "execution_graph": execution_graph,
                },
                log_handler=log_handler,  # 传递日志处理器
            )
            
            if ws_connections:
                context._ws_connections = ws_connections
            
            execution_id = context.execution_id
            self.active_executions[execution_id] = context
            
            await context.log(f"🚀 开始执行流程: {flow.name}", "INFO")
            
            # 3. 找到起始节点
            start_nodes = execution_graph["start_nodes"]
            if not start_nodes:
                raise ValueError("未找到 START 节点")
            
            current_node_id = start_nodes[0]
            await context.log(f"▶ 从节点 {current_node_id} 开始", "INFO")
            
            # 4. 执行循环
            visited = set()
            execution_stack = []  # 用于循环控制
            
            while current_node_id:
                # 防止无限循环
                loop_key = f"{current_node_id}_{len(execution_stack)}"
                if loop_key in visited:
                    await context.log("⚠️ 检测到无限循环，强制退出", "WARNING")
                    break
                visited.add(loop_key)
                
                # 获取当前节点
                node = execution_graph["node_map"].get(current_node_id)
                if not node:
                    await context.log(f"✗ 节点不存在: {current_node_id}", "ERROR")
                    break
                
                # 执行节点
                await context.log(f"\n{'='*60}", "DEBUG")
                await context.log(f"▶ 执行节点: {node.id} ({node.type})", "INFO")
                
                try:
                    result = await self._execute_node(node, context)
                    
                    # 处理执行结果
                    if result["status"] == "completed":
                        # 成功
                        await context.log(f"✓ 节点执行成功", "INFO")
                        
                        # 将输出写入特殊变量，供后续节点引用
                        output = result.get("output")
                        if output is not None:
                            context.set_variable("_last_output", output)
                            context.set_variable("_last_node_id", node.id)
                            context.set_variable("_last_node_type", node.type)
                        
                        # 获取下一个节点
                        next_node_id = self._get_next_node(node, result, context)
                        
                        if not next_node_id or node.type == "end":
                            await context.log(f"\n{'='*60}", "DEBUG")
                            await context.log("✓ 流程执行完成", "INFO")
                            break
                        
                        current_node_id = next_node_id
                        
                    elif result["status"] == "branch":
                        # 条件分支
                        next_node_id = result.get("next_node")
                        await context.log(f"  ↪ 条件分支 → {next_node_id}", "INFO")
                        current_node_id = next_node_id
                        
                    elif result["status"] == "loop_continue":
                        # 循环继续
                        loop_var = result.get("loop_var")
                        items = context.get_variable(loop_var, [])
                        
                        if items:
                            # 还有元素，继续执行循环体
                            current_node_id = result.get("loop_body_start")
                        else:
                            # 循环结束
                            current_node_id = result.get("loop_end")
                            await context.log(f"  ↻ 循环结束", "INFO")
                            
                    elif result["status"] == "failed":
                        # 失败处理
                        action = await self._handle_error(node, result, context)
                        
                        if action == "stop":
                            break
                        elif action == "skip":
                            current_node_id = self._get_next_node(node, {"status": "completed"}, context)
                        elif action == "retry":
                            # 重试逻辑在 _execute_node 中处理
                            pass
                            
                except Exception as e:
                    logger.error(f"节点执行异常: {e}", exc_info=True)
                    await context.log(f"✗ 节点执行异常: {str(e)}", "ERROR")
                    break
            
            # 5. 整理结果
            await context.log(f"\n{'='*60}", "DEBUG")
            await context.log("✓ 流程执行结束", "INFO")
            
            return ExecutionResult(
                status="success",
                message="流程执行完成",
                execution_id=execution_id,
                logs=context.get_logs(max_logs=1000),
                variables=context.variables,
            )
            
        except FlowParseError as e:
            logger.error(f"流程解析失败: {e}")
            return ExecutionResult(
                status="error",
                message=str(e),
                execution_id=execution_id,
            )
            
        except Exception as e:
            logger.error(f"流程执行失败: {e}", exc_info=True)
            return ExecutionResult(
                status="error",
                message=str(e),
                error=traceback.format_exc(),
                execution_id=execution_id,
            )
            
        finally:
            # 清理
            if execution_id in self.active_executions:
                del self.active_executions[execution_id]
    
    async def _execute_node(
        self,
        node: Any,  # NodeDefinition
        context: FlowContext
    ) -> Dict[str, Any]:
        """
        执行单个节点
        
        Args:
            node: 节点定义
            context: 执行上下文
            
        Returns:
            执行结果
        """
        # 1. 获取节点处理器
        handler_class = self.registry.get(node.type)
        if not handler_class:
            return {
                "status": "failed",
                "error": f"未知节点类型: {node.type}"
            }
        
        handler = handler_class()
        
        # 2. 渲染参数（替换模板变量）
        params = node.data.get("params", {})
        rendered_params = context.render_template(params)
        
        # 读取打印结果标志
        print_result = node.data.get("print_result", False)
        
        # 读取输出变量名（从 node.data 读取，而不是 params）
        output_var = node.data.get("output_var")
        
        await context.log(f"  参数: {rendered_params}", "DEBUG")
        
        # 3. 调用执行前钩子
        await handler.pre_execute(rendered_params, context)
        
        # 4. 执行节点（带重试）
        max_retries = node.data.get("max_retries", 3)
        retry_count = 0
        
        while retry_count <= max_retries:
            try:
                result = await handler.execute(rendered_params, context)
                
                # 5. 调用执行后钩子
                await handler.post_execute(rendered_params, context, result)
                
                # 6. 写入输出变量
                if "output" in result:
                    if output_var:  # 使用前面从 raw params 读取的 output_var
                        context.set_variable(output_var, result["output"])
                        await context.log(f"  📤 输出变量: {output_var} = {str(result['output'])[:200]}", "INFO")
                
                # 7. 打印执行结果（如果启用）
                if print_result and "output" in result:
                    output = result["output"]
                    output_str = str(output)
                    if len(output_str) > 500:
                        output_str = output_str[:500] + "..."
                    await context.log(f"  🖨️ 执行结果: {output_str}", "INFO")
                
                return {"status": "completed", "result": result}
                
            except Exception as e:
                retry_count += 1
                
                if retry_count > max_retries:
                    return {
                        "status": "failed",
                        "error": str(e),
                        "traceback": traceback.format_exc()
                    }
                
                await context.log(f"  重试 {retry_count}/{max_retries}: {str(e)}", "WARNING")
                await asyncio.sleep(1)  # 重试前等待
        
        return {"status": "failed", "error": "Max retries exceeded"}
    
    def _get_next_node(
        self,
        node: Any,
        result: Dict[str, Any],
        context: FlowContext
    ) -> Optional[str]:
        """
        获取下一个节点 ID
        
        Args:
            node: 当前节点
            result: 执行结果
            context: 执行上下文
            
        Returns:
            下一个节点 ID，如果没有返回 None
        """
        # 优先从 execution_graph 的邻接表里找（由 edges 构建）
        exec_graph = context.metadata.get("execution_graph")
        if exec_graph:
            adj = exec_graph.get("adjacency_list", {})
            next_ids = adj.get(node.id, [])
            if next_ids:
                # 简单实现：只取第一个后继
                # TODO: 实现条件分支逻辑
                return next_ids[0]
        
        # 兼容：从节点的 next 字段获取
        next_ids = node.next
        
        if not next_ids:
            return None
        
        # 简单实现：只取第一个后继
        return next_ids[0]
    
    async def _handle_error(
        self,
        node: Any,
        result: Dict[str, Any],
        context: FlowContext
    ) -> str:
        """
        处理节点执行错误
        
        Args:
            node: 失败的节点
            result: 执行结果
            context: 执行上下文
            
        Returns:
            处理动作: "stop" | "skip" | "retry"
        """
        on_error = node.data.get("on_error", "stop")
        
        if on_error == "skip":
            await context.log(f"⚠️ 跳过失败节点: {node.id}", "WARNING")
            return "skip"
            
        elif on_error == "retry":
            await context.log(f"🔄 重试节点: {node.id}", "WARNING")
            return "retry"
            
        else:  # stop
            await context.log(f"✗ 停止执行，失败节点: {node.id}", "ERROR")
            await context.log(f"  错误: {result.get('error')}", "ERROR")
            return "stop"
    
    def get_active_executions(self) -> List[str]:
        """获取正在执行的流程 ID 列表"""
        return list(self.active_executions.keys())
    
    def get_execution_context(self, execution_id: str) -> Optional[FlowContext]:
        """获取执行上下文"""
        return self.active_executions.get(execution_id)
