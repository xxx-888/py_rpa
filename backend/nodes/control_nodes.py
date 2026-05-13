"""
控制流节点

包含节点:
1. control_start - 开始节点
2. control_end - 结束节点
3. control_condition - 条件分支
4. control_loop_for_each - 循环（遍历列表）
5. control_loop_repeat - 循环（重复次数）
6. control_wait - 等待延迟
7. control_log - 打印日志
"""
from typing import Dict, Any
from nodes.base import BaseNode
from nodes.registry import NodeRegistry
import logging
import json
import asyncio
import time

logger = logging.getLogger(__name__)

# ==================== START 节点 ====================
@NodeRegistry.register(
    "control_start",
    description="流程开始节点",
    params_schema={
        "type": "object",
        "properties": {
            "description": {"type": "string", "description": "开始节点描述"}
        }
    }
)
class ControlStartNode(BaseNode):
    """流程开始节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        开始节点 - 流程入口
        
        Returns:
            {"status": "completed"}
        """
        await context.log("▶ 流程开始", "INFO")
        return {"status": "completed"}


# ==================== END 节点 ====================
@NodeRegistry.register(
    "control_end",
    description="流程结束节点",
    params_schema={
        "type": "object",
        "properties": {
            "description": {"type": "string", "description": "结束节点描述"},
            "output_var": {"type": "string", "description": "最终输出变量（可选）"}
        }
    }
)
class ControlEndNode(BaseNode):
    """流程结束节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        结束节点 - 流程出口
        
        Returns:
            {"status": "completed", "finished": True}
        """
        output_var = params.get("output_var")
        
        if output_var:
            final_output = context.get_variable(output_var)
            await context.log(f"▶ 流程结束，输出: {final_output}", "INFO")
            return {"status": "completed", "finished": True, "output": final_output}
        else:
            await context.log("▶ 流程结束", "INFO")
            return {"status": "completed", "finished": True}


# ==================== 条件分支节点 ====================
@NodeRegistry.register(
    "control_condition",
    description="条件分支（if-else）",
    params_schema={
        "type": "object",
        "properties": {
            "condition": {"type": "string", "description": "条件表达式（Python 语法）"},
            "true_branch": {"type": "string", "description": "条件为真时的下一个节点 ID"},
            "false_branch": {"type": "string", "description": "条件为假时的下一个节点 ID"}
        },
        "required": ["condition", "true_branch"]
    }
)
class ControlConditionNode(BaseNode):
    """条件分支节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        条件分支
        
        Args:
            params: {
                "condition": "{{age}} >= 18",
                "true_branch": "node_2",
                "false_branch": "node_3"
            }
            
        Returns:
            {"status": "branch", "next_node": "node_2"}
        """
        condition = params.get("condition", "")
        true_branch = params.get("true_branch", "")
        false_branch = params.get("false_branch", "")
        
        if not condition:
            return {"status": "error", "error": "缺少 condition 参数"}
        
        await context.log(f"  判断条件: {condition}", "INFO")
        
        try:
            # 构建评估环境（注入变量）
            eval_env = {
                "context": context,
                "variables": context.variables,
            }
            # 添加所有变量到评估环境
            eval_env.update(context.variables)
            
            # 评估条件
            result = eval(condition, {"__builtins__": {}}, eval_env)
            
            if result:
                await context.log(f"  ✓ 条件为真 → {true_branch}", "INFO")
                return {"status": "branch", "next_node": true_branch}
            else:
                await context.log(f"  ✓ 条件为假 → {false_branch}", "INFO")
                return {"status": "branch", "next_node": false_branch or true_branch}
                
        except Exception as e:
            return {"status": "error", "error": f"条件评估失败: {str(e)}"}


# ==================== FOR-EACH 循环节点 ====================
@NodeRegistry.register(
    "control_loop_for_each",
    description="循环（遍历列表）",
    params_schema={
        "type": "object",
        "properties": {
            "list_var": {"type": "string", "description": "要遍历的列表变量名"},
            "item_var": {"type": "string", "description": "每次迭代的变量名"},
            "loop_body_start": {"type": "string", "description": "循环体起始节点 ID"},
            "loop_end": {"type": "string", "description": "循环结束后的节点 ID"}
        },
        "required": ["list_var", "item_var", "loop_body_start"]
    }
)
class ControlLoopForEachNode(BaseNode):
    """For-Each 循环节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        For-Each 循环
        
        Args:
            params: {
                "list_var": "items",
                "item_var": "current_item",
                "loop_body_start": "process_item",
                "loop_end": "end_node"
            }
            
        Returns:
            {"status": "loop_continue", "loop_var": "items", ...}
        """
        list_var = params.get("list_var", "")
        item_var = params.get("item_var", "")
        loop_body_start = params.get("loop_body_start", "")
        loop_end = params.get("loop_end", "")
        
        if not list_var or not item_var:
            return {"status": "error", "error": "缺少 list_var 或 item_var 参数"}
        
        # 获取列表
        items = context.get_variable(list_var, [])
        
        if not isinstance(items, list):
            return {"status": "error", "error": f"变量 {list_var} 不是列表类型"}
        
        await context.log(f"  ⟳ 开始循环: {len(items)} 个元素", "INFO")
        
        # 初始化循环状态
        if "current_index" not in context.variables:
            context.set_variable("current_index", 0)
        
        current_index = context.get_variable("current_index", 0)
        
        if current_index < len(items):
            # 设置当前元素变量
            context.set_variable(item_var, items[current_index])
            context.set_variable("current_index", current_index + 1)
            
            await context.log(f"  ⟳ 循环 {current_index + 1}/{len(items)}", "INFO")
            
            return {
                "status": "loop_continue",
                "loop_var": list_var,
                "loop_body_start": loop_body_start,
                "loop_end": loop_end
            }
        else:
            # 循环结束，清理状态
            if "current_index" in context.variables:
                del context.variables["current_index"]
            
            await context.log(f"  ✓ 循环结束", "INFO")
            
            return {
                "status": "loop_end",
                "next_node": loop_end
            }


# ==================== 重复次数循环节点 ====================
@NodeRegistry.register(
    "control_loop_repeat",
    description="循环（重复次数）",
    params_schema={
        "type": "object",
        "properties": {
            "times": {"type": "integer", "description": "重复次数"},
            "loop_body_start": {"type": "string", "description": "循环体起始节点 ID"},
            "loop_end": {"type": "string", "description": "循环结束后的节点 ID"}
        },
        "required": ["times", "loop_body_start"]
    }
)
class ControlLoopRepeatNode(BaseNode):
    """重复次数循环节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        重复次数循环
        
        Args:
            params: {
                "times": 5,
                "loop_body_start": "process",
                "loop_end": "end"
            }
            
        Returns:
            {"status": "loop_continue", ...}
        """
        times = params.get("times", 0)
        loop_body_start = params.get("loop_body_start", "")
        loop_end = params.get("loop_end", "")
        
        if times <= 0:
            return {"status": "error", "error": "times 必须大于 0"}
        
        await context.log(f"  ⟳ 开始循环: 重复 {times} 次", "INFO")
        
        # 初始化循环状态
        loop_key = f"loop_repeat_{id(self)}"
        
        if loop_key not in context.variables:
            context.set_variable(loop_key, 0)
        
        current_iteration = context.get_variable(loop_key, 0)
        
        if current_iteration < times:
            # 更新迭代计数
            context.set_variable(loop_key, current_iteration + 1)
            context.set_variable("current_iteration", current_iteration + 1)
            context.set_variable("total_iterations", times)
            
            await context.log(f"  ⟳ 循环 {current_iteration + 1}/{times}", "INFO")
            
            return {
                "status": "loop_continue",
                "loop_var": loop_key,
                "loop_body_start": loop_body_start,
                "loop_end": loop_end
            }
        else:
            # 循环结束，清理状态
            if loop_key in context.variables:
                del context.variables[loop_key]
            if "current_iteration" in context.variables:
                del context.variables["current_iteration"]
            if "total_iterations" in context.variables:
                del context.variables["total_iterations"]
            
            await context.log(f"  ✓ 循环结束", "INFO")
            
            return {
                "status": "loop_end",
                "next_node": loop_end
            }


# ==================== 等待延迟节点 ====================
@NodeRegistry.register(
    "control_wait",
    description="等待延迟（毫秒）",
    params_schema={
        "type": "object",
        "properties": {
            "delay": {"type": "integer", "description": "延迟时间（毫秒）", "default": 1000},
            "reason": {"type": "string", "description": "延迟原因（可选，用于日志）"}
        },
        "required": ["delay"]
    }
)
class ControlWaitNode(BaseNode):
    """等待延迟节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        等待指定时间
        
        Args:
            params: {
                "delay": 2000,  # 2秒
                "reason": "等待页面加载"
            }
            
        Returns:
            {"status": "success", "output": True}
        """
        delay = params.get("delay", 1000)
        reason = params.get("reason", "")
        
        if delay <= 0:
            return {"status": "error", "error": "delay 必须大于 0"}
        
        log_msg = f"  等待 {delay}ms"
        if reason:
            log_msg += f" ({reason})"
        
        await context.log(log_msg, "INFO")
        
        # 强制同步打印到控制台（不受 async 影响）
        import sys
        import time
        print(f"[DEBUG] ControlWaitNode.execute() 被调用，delay={delay}", file=sys.stderr, flush=True)
        
        # 记录开始时间
        start_real = time.time()
        await context.log(f"  ⏳ 开始等待 {delay}ms... (开始时间: {start_real:.2f})", "INFO")
        
        # 执行等待
        sleep_sec = delay / 1000.0
        await context.log(f"  ⏳ 调用 asyncio.sleep({sleep_sec} 秒)...", "INFO")
        print(f"[DEBUG] 准备调用 asyncio.sleep({sleep_sec})...", file=sys.stderr, flush=True)
        
        await asyncio.sleep(sleep_sec)
        
        print(f"[DEBUG] asyncio.sleep() 已完成！", file=sys.stderr, flush=True)
        
        # 等待完成
        end_real = time.time()
        elapsed = end_real - start_real
        await context.log(f"  ✓ 等待完成！实际等待: {elapsed:.2f}秒 (结束时间: {end_real:.2f})", "INFO")
        print(f"[DEBUG] 等待完成，实际等待: {elapsed} 秒", file=sys.stderr, flush=True)
        return {"status": "success", "output": True}


# ==================== 打印日志节点 ====================
@NodeRegistry.register(
    "control_log",
    description="打印日志消息（支持显示上一个节点的输出）",
    params_schema={
        "type": "object",
        "properties": {
            "message": {"type": "string", "description": "要打印的消息（支持 {{变量名}} 和 {{_last_output}}）"},
            "level": {
                "type": "string",
                "enum": ["INFO", "WARNING", "ERROR", "DEBUG"],
                "default": "INFO"
            },
            "include_variables": {"type": "boolean", "description": "是否包含当前所有变量", "default": False},
            "show_last_output": {"type": "boolean", "description": "是否显示上一个节点的输出", "default": False}
        },
        "required": ["message"]
    }
)
class ControlLogNode(BaseNode):
    """打印日志节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        打印日志消息
        
        Args:
            params: {
                "message": "当前处理: {{username}}",
                "level": "INFO",
                "include_variables": True,
                "show_last_output": True  # 显示上一个节点的输出
            }
            
        Returns:
            {"status": "success", "output": True}
        """
        message = params.get("message", "")
        level = params.get("level", "INFO")
        include_variables = params.get("include_variables", False)
        show_last_output = params.get("show_last_output", False)
        
        if not message:
            return {"status": "error", "error": "缺少 message 参数"}
        
        # 渲染消息中的变量
        try:
            from string import Template
            template = Template(message)
            rendered_message = template.safe_substitute(context.variables)
        except Exception:
            rendered_message = message
        
        # 打印主消息
        await context.log(f"  📝 {rendered_message}", level)
        
        # 如果需要，显示上一个节点的输出
        if show_last_output:
            last_output = context.get_variable("_last_output")
            last_node_id = context.get_variable("_last_node_id", "未知")
            
            if last_output is not None:
                output_str = str(last_output)
                if len(output_str) > 500:
                    output_str = output_str[:500] + "..."
                
                await context.log(f"  📤 上一个节点 ({last_node_id}) 的输出:", "INFO")
                await context.log(f"     {output_str}", "INFO")
            else:
                await context.log(f"  📤 上一个节点 ({last_node_id}) 没有输出", "WARNING")
        
        # 如果需要，打印当前所有变量
        if include_variables:
            await context.log(f"  📊 当前变量: {context.variables}", "DEBUG")
        
        return {"status": "success", "output": rendered_message}


# 导出所有节点类
__all__ = [
    "ControlStartNode",
    "ControlEndNode",
    "ControlConditionNode",
    "ControlLoopForEachNode",
    "ControlLoopRepeatNode",
    "ControlWaitNode",
    "ControlLogNode",
]
