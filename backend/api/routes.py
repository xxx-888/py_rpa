"""
FastAPI 路由 - 前端调用的 API 接口

包含:
1. POST /api/flow/execute - 执行流程（异步）
2. GET /api/flow/status/{task_id} - 查询执行状态
3. GET /api/flow/logs/{task_id} - 查询执行日志
4. DELETE /api/flow/task/{task_id} - 取消/删除任务
5. POST /api/flow/validate - 验证流程
6. POST /api/flow/save - 保存流程
7. GET /api/flow/load - 加载流程
8. WebSocket /ws/{task_id} - 实时日志推送（按任务隔离）
"""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Dict, List, Any, Optional
from pydantic import BaseModel
import logging
import json
import uuid
import asyncio

from engine.scheduler import Scheduler
from engine.parser import FlowParseError
from services.task_manager import task_manager, TaskStatus

logger = logging.getLogger(__name__)

router = APIRouter()

# ==================== 数据模型 ====================
class NodeModel(BaseModel):
    """节点模型"""
    id: str
    type: str
    data: Dict[str, Any]
    position: Optional[Dict[str, float]] = None
    next: Optional[List[str]] = []


class EdgeModel(BaseModel):
    """边模型"""
    id: str
    source: str
    target: str
    sourceHandle: Optional[str] = None
    targetHandle: Optional[str] = None


class FlowModel(BaseModel):
    """流程模型"""
    nodes: List[NodeModel]
    edges: List[EdgeModel]
    name: Optional[str] = "Untitled Flow"
    description: Optional[str] = ""


class ExecuteRequest(BaseModel):
    """执行请求"""
    flow: FlowModel
    initial_vars: Optional[Dict[str, Any]] = {}


class ExecuteResponse(BaseModel):
    """执行响应"""
    status: str
    message: str
    execution_id: Optional[str] = None
    logs: Optional[List[Dict]] = None
    variables: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# ==================== API 路由 ====================
@router.get("/")
async def root():
    """根路径"""
    return {
        "service": "RPA 执行引擎",
        "version": "2.0.0",
        "status": "running",
        "endpoints": {
            "execute": "POST /api/flow/execute (异步)",
            "status": "GET /api/flow/status/{task_id}",
            "logs": "GET /api/flow/logs/{task_id}",
            "cancel": "DELETE /api/flow/task/{task_id}",
            "validate": "POST /api/flow/validate",
            "save": "POST /api/flow/save",
            "nodes": "GET /api/nodes",
        }
    }


@router.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy"}


async def execute_flow_background(task_id: str, flow_data: Dict[str, Any], initial_vars: Dict[str, Any]):
    """
    后台执行流程（异步任务）
    
    Args:
        task_id: 任务ID
        flow_data: 流程数据
        initial_vars: 初始变量
    """
    try:
        # 更新任务状态为执行中
        task_manager.update_task_status(task_id, TaskStatus.RUNNING)
        
        # 推送状态更新到 WebSocket
        await task_manager.broadcast_to_task(task_id, {
            "type": "status",
            "data": {"status": "running"}
        })
        
        # 获取任务对象（用于 WebSocket 推送）
        task = task_manager.get_task(task_id)
        
        # 自定义日志处理器：追加日志并推送到 WebSocket
        def log_handler(log_entry: Dict[str, Any]):
            task_manager.append_log(task_id, log_entry)
            # 通过 WebSocket 推送日志
            if task and task.websocket_connections:
                asyncio.create_task(
                    task_manager.broadcast_to_task(task_id, {
                        "type": "log",
                        "data": log_entry
                    })
                )
        
        # 执行流程
        scheduler = Scheduler()
        result = await scheduler.execute(
            flow_data=flow_data,
            initial_vars=initial_vars,
            log_handler=log_handler,  # 传入自定义日志处理器
        )
        
        # 更新任务结果
        task_manager.set_result(task_id, {
            "status": result.status,
            "message": result.message,
            "execution_id": result.execution_id,
            "logs": result.logs,
            "variables": result.variables,
            "error": result.error
        })
        
        # 推送完成消息到 WebSocket
        if task and task.websocket_connections:
            await task_manager.broadcast_to_task(task_id, {
                "type": "complete",
                "data": {
                    "status": result.status,
                    "message": result.message
                }
            })
            
            # 推送最终状态
            await task_manager.broadcast_to_task(task_id, {
                "type": "status",
                "data": {"status": result.status}
            })
        
        logger.info(f"✅ 任务执行完成: {task_id} - {result.status}")
        
    except Exception as e:
        logger.error(f"❌ 任务执行失败: {task_id} - {e}", exc_info=True)
        task_manager.set_error(task_id, str(e))
        
        # 推送错误消息到 WebSocket
        task = task_manager.get_task(task_id)
        if task and task.websocket_connections:
            await task_manager.broadcast_to_task(task_id, {
                "type": "error",
                "data": {"error": str(e)}
            })
            
            # 推送失败状态
            await task_manager.broadcast_to_task(task_id, {
                "type": "status",
                "data": {"status": "failed"}
            })


@router.post("/flow/execute")
async def execute_flow(request: ExecuteRequest, background_tasks: BackgroundTasks):
    """
    执行流程 - 异步接口
    
    立即返回任务ID，前端通过轮询或 WebSocket 获取执行状态和日志。
    """
    try:
        logger.info(f"收到执行请求: {request.flow.name}")
        
        # 创建任务
        task = task_manager.create_task(
            flow_data=request.flow.model_dump(),
            initial_vars=request.initial_vars
        )
        
        # 在后台执行流程
        background_tasks.add_task(
            execute_flow_background,
            task.task_id,
            request.flow.model_dump(),
            request.initial_vars
        )
        
        logger.info(f"🚀 任务已提交到后台执行: {task.task_id}")
        
        return {
            "status": "pending",
            "message": "任务已提交，正在执行中",
            "task_id": task.task_id,
            "created_at": task.created_at.isoformat()
        }
        
    except Exception as e:
        logger.error(f"提交任务失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/flow/status/{task_id}")
async def get_flow_status(task_id: str):
    """
    查询任务执行状态
    
    返回任务当前状态：pending/running/completed/failed/cancelled
    """
    task = task_manager.get_task(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    return {
        "task_id": task.task_id,
        "status": task.status.value,
        "created_at": task.created_at.isoformat(),
        "started_at": task.started_at.isoformat() if task.started_at else None,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
    }


@router.get("/flow/logs/{task_id}")
async def get_flow_logs(task_id: str, offset: int = 0, limit: int = 100):
    """
    查询任务执行日志
    
    支持分页：offset=起始位置, limit=返回条数
    """
    task = task_manager.get_task(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    # 分页返回日志
    logs = task.logs[offset:offset + limit]
    
    return {
        "task_id": task.task_id,
        "status": task.status.value,
        "total_logs": len(task.logs),
        "offset": offset,
        "limit": limit,
        "logs": logs,
        "result": task.result if task.status == TaskStatus.COMPLETED else None,
        "error": task.error if task.status == TaskStatus.FAILED else None,
    }


@router.delete("/flow/task/{task_id}")
async def cancel_or_delete_task(task_id: str):
    """
    取消或删除任务
    
    - 如果任务正在执行中，则取消执行
    - 如果任务已完成或失败，则删除任务记录
    """
    task = task_manager.get_task(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
    
    if task.status == TaskStatus.RUNNING:
        # 取消执行（注意：当前实现无法真正中断执行，只能标记状态）
        task_manager.cancel_task(task_id)
        return {
            "status": "cancelled",
            "message": f"任务已取消: {task_id}"
        }
    else:
        # 删除任务
        task_manager.delete_task(task_id)
        return {
            "status": "deleted",
            "message": f"任务已删除: {task_id}"
        }


@router.post("/flow/validate")
async def validate_flow(flow: FlowModel):
    """
    验证流程合法性
    
    检查:
    1. 是否有 START 和 END 节点
    2. 节点连接是否合法
    3. 参数是否完整
    """
    try:
        from engine.parser import FlowParser
        
        parser = FlowParser(flow.model_dump())
        parser.parse()
        
        return {
            "valid": True,
            "message": "流程验证通过",
            "node_count": len(flow.nodes)
        }
        
    except FlowParseError as e:
        return {
            "valid": False,
            "message": str(e),
            "errors": [str(e)]
        }
        
    except Exception as e:
        logger.error(f"验证失败: {e}")
        return {
            "valid": False,
            "message": f"验证异常: {str(e)}"
        }


@router.post("/flow/save")
async def save_flow(flow: FlowModel):
    """
    保存流程到本地文件
    
    实际项目中应该保存到数据库。
    """
    try:
        import os
        
        # 创建 flows 目录
        flows_dir = "flows"
        os.makedirs(flows_dir, exist_ok=True)
        
        # 生成文件名
        flow_id = str(uuid.uuid4())
        filename = f"{flows_dir}/{flow.name or flow_id}.json"
        
        # 保存
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(flow.model_dump(), f, ensure_ascii=False, indent=2)
        
        logger.info(f"流程已保存: {filename}")
        
        return {
            "status": "success",
            "message": "流程保存成功",
            "filename": filename
        }
        
    except Exception as e:
        logger.error(f"保存失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/flow/load/{name}")
async def load_flow(name: str):
    """
    加载流程
    
    Args:
        name: 流程名称
    """
    try:
        import os
        
        filename = f"flows/{name}.json"
        
        if not os.path.exists(filename):
            raise HTTPException(status_code=404, detail=f"流程不存在: {name}")
        
        with open(filename, "r", encoding="utf-8") as f:
            flow_data = json.load(f)
        
        return flow_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"加载失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/nodes")
async def list_nodes():
    """
    列出所有可用的节点类型
    
    前端用它来构建节点面板。
    """
    from nodes.registry import NodeRegistry
    
    nodes = NodeRegistry.list_nodes()
    
    return {
        "nodes": nodes,
        "count": len(nodes)
    }


@router.get("/flows")
async def list_flows():
    """
    获取所有已保存的流程列表
    """
    try:
        import os
        
        flows_dir = "flows"
        if not os.path.exists(flows_dir):
            return {"flows": []}
        
        flows = []
        for filename in os.listdir(flows_dir):
            if filename.endswith(".json"):
                flow_name = filename[:-5]  # 去掉 .json 后缀
                filepath = os.path.join(flows_dir, filename)
                stat = os.stat(filepath)
                flows.append({
                    "name": flow_name,
                    "created_at": stat.st_ctime,
                    "updated_at": stat.st_mtime,
                    "size": stat.st_size,
                })
        
        # 按更新时间倒序排列
        flows.sort(key=lambda x: x["updated_at"], reverse=True)
        
        return {"flows": flows}
        
    except Exception as e:
        logger.error(f"获取流程列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/flow/{name}")
async def delete_flow(name: str):
    """
    删除指定的流程
    """
    try:
        import os
        
        filename = f"flows/{name}.json"
        
        if not os.path.exists(filename):
            raise HTTPException(status_code=404, detail=f"流程不存在: {name}")
        
        os.remove(filename)
        logger.info(f"流程已删除: {filename}")
        
        return {
            "status": "success",
            "message": f"流程「{name}」已删除"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/flow/export/{name}")
async def export_flow(name: str):
    """
    导出流程（返回完整的 JSON 数据）
    """
    try:
        import os
        
        filename = f"flows/{name}.json"
        
        if not os.path.exists(filename):
            raise HTTPException(status_code=404, detail=f"流程不存在: {name}")
        
        with open(filename, "r", encoding="utf-8") as f:
            flow_data = json.load(f)
        
        return flow_data
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"导出失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/flow/import")
async def import_flow(flow: FlowModel):
    """
    导入流程（保存上传的流程数据）
    """
    try:
        import os
        
        # 创建 flows 目录
        flows_dir = "flows"
        os.makedirs(flows_dir, exist_ok=True)
        
        # 生成文件名
        filename = f"{flows_dir}/{flow.name or 'imported'}.json"
        
        # 保存
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(flow.model_dump(), f, ensure_ascii=False, indent=2)
        
        logger.info(f"流程已导入: {filename}")
        
        return {
            "status": "success",
            "message": "流程导入成功",
            "filename": filename
        }
        
    except Exception as e:
        logger.error(f"导入失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ==================== WebSocket 路由 ====================
@router.websocket("/ws/{task_id}")
async def websocket_endpoint(websocket: WebSocket, task_id: str):
    """
    WebSocket 端点 - 实时日志推送（按任务隔离）
    
    前端连接后，后端会实时推送该任务的执行日志和状态更新。
    
    消息格式:
    - {"type": "log", "data": {...}}  # 日志条目
    - {"type": "complete", "data": {...}}  # 执行完成
    - {"type": "error", "data": {...}}  # 执行错误
    """
    await websocket.accept()
    
    # 验证任务是否存在
    task = task_manager.get_task(task_id)
    if not task:
        await websocket.send_json({
            "type": "error",
            "data": {"error": f"任务不存在: {task_id}"}
        })
        await websocket.close()
        return
    
    # 将 WebSocket 连接添加到任务
    task_manager.add_websocket(task_id, websocket)
    
    logger.info(f"📡 WebSocket 连接建立: 任务={task_id}")
    
    try:
        # 发送历史日志（如果任务已经开始）
        if task.logs:
            await websocket.send_json({
                "type": "history",
                "data": {
                    "status": task.status.value,
                    "logs": task.logs
                }
            })
        
        # 如果任务已完成，发送最终结果
        if task.status == TaskStatus.COMPLETED:
            await websocket.send_json({
                "type": "complete",
                "data": task.result
            })
        elif task.status == TaskStatus.FAILED:
            await websocket.send_json({
                "type": "error",
                "data": {"error": task.error}
            })
        
        # 保持连接，等待前端主动断开或接收前端消息
        while True:
            data = await websocket.receive_text()
            
            # 可以处理前端的命令（如暂停、停止等）
            message = json.loads(data)
            logger.debug(f"收到 WebSocket 消息: {message}")
            
            # 处理前端命令
            if message.get("action") == "cancel":
                task_manager.cancel_task(task_id)
                await websocket.send_json({
                    "type": "cancelled",
                    "data": {"message": "任务已取消"}
                })
            
    except WebSocketDisconnect:
        task_manager.remove_websocket(task_id, websocket)
        logger.info(f"📡 WebSocket 正常断开: 任务={task_id}")
        
    except Exception as e:
        logger.error(f"WebSocket 异常: {e}")
        task_manager.remove_websocket(task_id, websocket)


# 导出
__all__ = ["router"]
