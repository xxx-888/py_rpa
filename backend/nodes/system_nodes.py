"""
系统操作节点

包含节点:
1. system_file_read - 读取文件
2. system_file_write - 写入文件
3. system_http_request - HTTP 请求
4. system_run_command - 执行系统命令
5. system_clipboard - 剪贴板操作
"""
from typing import Dict, Any
from nodes.base import BaseNode
from nodes.registry import NodeRegistry
import logging
import os
import json

logger = logging.getLogger(__name__)

# ==================== 文件读取节点 ====================
@NodeRegistry.register(
    "system_file_read",
    description="读取文件内容",
    params_schema={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "文件路径"},
            "encoding": {"type": "string", "default": "utf-8"},
            "binary": {"type": "boolean", "default": False}
        },
        "required": ["file_path"]
    }
)
class SystemFileReadNode(BaseNode):
    """文件读取节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        读取文件
        
        Args:
            params: {
                "file_path": "data.txt",
                "encoding": "utf-8",
                "binary": False
            }
            
        Returns:
            {"status": "success", "output": "文件内容"}
        """
        file_path = params.get("file_path", "")
        encoding = params.get("encoding", "utf-8")
        binary = params.get("binary", False)
        
        if not file_path:
            return {"status": "error", "error": "缺少 file_path 参数"}
        
        if not os.path.exists(file_path):
            return {"status": "error", "error": f"文件不存在: {file_path}"}
        
        await context.log(f"  读取文件: {file_path}", "INFO")
        
        try:
            if binary:
                # 二进制模式
                with open(file_path, "rb") as f:
                    import base64
                    content = base64.b64encode(f.read()).decode("utf-8")
                    result = content
            else:
                # 文本模式
                with open(file_path, "r", encoding=encoding) as f:
                    result = f.read()
            
            await context.log(f"  ✓ 读取完成: {len(result)} 字符", "INFO")
            
            return {
                "status": "success",
                "output": result,
                "file_size": os.path.getsize(file_path)
            }
            
        except Exception as e:
            return {"status": "error", "error": f"读取文件失败: {str(e)}"}


# ==================== 文件写入节点 ====================
@NodeRegistry.register(
    "system_file_write",
    description="写入文件",
    params_schema={
        "type": "object",
        "properties": {
            "file_path": {"type": "string", "description": "文件路径"},
            "content": {"type": "string", "description": "要写入的内容"},
            "mode": {"type": "string", "enum": ["write", "append"], "default": "write"},
            "encoding": {"type": "string", "default": "utf-8"}
        },
        "required": ["file_path", "content"]
    }
)
class SystemFileWriteNode(BaseNode):
    """文件写入节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        写入文件
        
        Args:
            params: {
                "file_path": "output.txt",
                "content": "Hello World",
                "mode": "write",
                "encoding": "utf-8"
            }
            
        Returns:
            {"status": "success", "output": "/path/to/output.txt"}
        """
        file_path = params.get("file_path", "")
        content = params.get("content", "")
        mode = params.get("mode", "write")
        encoding = params.get("encoding", "utf-8")
        
        if not file_path:
            return {"status": "error", "error": "缺少 file_path 参数"}
        
        await context.log(f"  写入文件: {file_path}", "INFO")
        
        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            
            write_mode = "w" if mode == "write" else "a"
            
            with open(file_path, write_mode, encoding=encoding) as f:
                f.write(content)
            
            await context.log(f"  ✓ 写入完成", "INFO")
            
            return {
                "status": "success",
                "output": file_path,
                "bytes_written": len(content.encode(encoding))
            }
            
        except Exception as e:
            return {"status": "error", "error": f"写入文件失败: {str(e)}"}


# ==================== HTTP 请求节点 ====================
@NodeRegistry.register(
    "system_http_request",
    description="发送 HTTP 请求",
    params_schema={
        "type": "object",
        "properties": {
            "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE"], "default": "GET"},
            "url": {"type": "string", "description": "请求 URL"},
            "headers": {"type": "object", "description": "请求头"},
            "body": {"type": "object", "description": "请求体（JSON）"},
            "timeout": {"type": "integer", "default": 30000}
        },
        "required": ["url"]
    }
)
class SystemHttpRequestNode(BaseNode):
    """HTTP 请求节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        发送 HTTP 请求
        
        Args:
            params: {
                "method": "POST",
                "url": "https://api.example.com/data",
                "headers": {"Content-Type": "application/json"},
                "body": {"key": "value"},
                "timeout": 30000
            }
            
        Returns:
            {"status": "success", "output": {"status_code": 200, "body": {...}}}
        """
        method = params.get("method", "GET")
        url = params.get("url", "")
        headers = params.get("headers", {})
        body = params.get("body")
        timeout = params.get("timeout", 30000) / 1000  # 转换为秒
        
        if not url:
            return {"status": "error", "error": "缺少 url 参数"}
        
        await context.log(f"  HTTP {method}: {url}", "INFO")
        
        try:
            import httpx
            
            async with httpx.AsyncClient() as client:
                if method == "GET":
                    response = await client.get(url, headers=headers, timeout=timeout)
                elif method == "POST":
                    response = await client.post(url, headers=headers, json=body, timeout=timeout)
                elif method == "PUT":
                    response = await client.put(url, headers=headers, json=body, timeout=timeout)
                elif method == "DELETE":
                    response = await client.delete(url, headers=headers, timeout=timeout)
                else:
                    return {"status": "error", "error": f"不支持的 HTTP 方法: {method}"}
                
                result = {
                    "status_code": response.status_code,
                    "headers": dict(response.headers),
                    "body": response.text
                }
                
                # 尝试解析 JSON
                try:
                    result["json"] = response.json()
                except:
                    pass
                
                await context.log(f"  ✓ HTTP {response.status_code}", "INFO")
                
                return {
                    "status": "success",
                    "output": result
                }
                
        except ImportError:
            await context.log("  ⚠️ httpx 未安装，使用模拟模式", "WARNING")
            return {
                "status": "success",
                "output": {
                    "status_code": 200,
                    "body": f"[模拟响应] 请求 {method} {url}",
                    "simulated": True
                }
            }
            
        except Exception as e:
            return {"status": "error", "error": f"HTTP 请求失败: {str(e)}"}


# ==================== 执行命令节点 ====================
@NodeRegistry.register(
    "system_run_command",
    description="执行系统命令",
    params_schema={
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "要执行的命令"},
            "shell": {"type": "boolean", "default": True},
            "timeout": {"type": "integer", "default": 60000}
        },
        "required": ["command"]
    }
)
class SystemRunCommandNode(BaseNode):
    """执行系统命令节点"""
    
    async def execute(self, params: Dict[str, Any], context) -> Dict[str, Any]:
        """
        执行系统命令
        
        Args:
            params: {
                "command": "ls -la",
                "shell": True,
                "timeout": 60000
            }
            
        Returns:
            {"status": "success", "output": {"stdout": "...", "stderr": "...", "returncode": 0}}
        """
        command = params.get("command", "")
        shell = params.get("shell", True)
        timeout = params.get("timeout", 60000) / 1000
        
        if not command:
            return {"status": "error", "error": "缺少 command 参数"}
        
        await context.log(f"  执行命令: {command}", "INFO")
        
        try:
            import asyncio
            
            process = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout
            )
            
            result = {
                "stdout": stdout.decode("utf-8", errors="ignore"),
                "stderr": stderr.decode("utf-8", errors="ignore"),
                "returncode": process.returncode
            }
            
            await context.log(f"  ✓ 命令执行完成 (returncode={process.returncode})", "INFO")
            
            return {
                "status": "success",
                "output": result
            }
            
        except asyncio.TimeoutError:
            return {"status": "error", "error": f"命令执行超时: {timeout}秒"}
            
        except Exception as e:
            return {"status": "error", "error": f"命令执行失败: {str(e)}"}


# 导出所有节点类
__all__ = [
    "SystemFileReadNode",
    "SystemFileWriteNode",
    "SystemHttpRequestNode",
    "SystemRunCommandNode",
]
