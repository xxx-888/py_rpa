"""
FastAPI 主应用 - RPA 执行引擎入口

启动方式:
    python main.py
    
    API 文档:
    - Swagger UI: <INTERNAL_URL_REDACTED>
    - ReDoc: <INTERNAL_URL_REDACTED>
"""
import sys
import asyncio
import warnings

# Windows 上必须设置 ProactorEventLoopPolicy，否则 asyncio.create_subprocess_exec
# （Playwright 启动浏览器时用到）会抛 NotImplementedError
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

# 抑制 Windows ProactorEventLoop 在解释器关闭时产生的 ResourceWarning
# 这是 Python 3.11+ 的已知问题，不影响功能
warnings.filterwarnings("ignore", category=ResourceWarning, 
                       message=".*unclosed transport.*")
warnings.filterwarnings("ignore", category=ResourceWarning,
                       message=".*I/O operation on closed pipe.*")

# warnings.filterwarnings 在解释器关闭（GC 阶段）已失效，
# 必须用 sys.unraisablehook 才能兜住此时抛出的 transport 错误
def _suppress_transport_warnings(unraisable):
    try:
        exc = unraisable.exc_value
        if exc and ("unclosed transport" in str(exc) or "I/O operation on closed pipe" in str(exc)):
            return  # 直接吞掉，不打印
    except Exception:
        pass
    try:
        sys.__unraisablehook__(unraisable)
    except Exception:
        pass

sys.unraisablehook = _suppress_transport_warnings

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import logging
import time

from api.routes import router
from nodes.registry import autodiscover_nodes
from services.task_manager import task_manager

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ==================== 应用生命周期 ====================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    
    启动时执行:
    - 自动发现并注册节点
    - 初始化调度器
    
    关闭时执行:
    - 清理资源
    - 关闭浏览器实例
    """
    # ===== 启动事件 =====
    logger.info("=" * 60)
    logger.info("🚀 RPA 执行引擎启动中...")
    logger.info("=" * 60)
    
    # 1. 自动发现并注册节点
    logger.info("📦 自动发现节点模块...")
    try:
        autodiscover_nodes("nodes")
        from nodes.registry import NodeRegistry
        registered_nodes = NodeRegistry.list_nodes()
        logger.info(f"✓ 已注册 {len(registered_nodes)} 个节点类型")
        for node in registered_nodes:
            logger.info(f"  - {node['type']}: {node['description']}")
    except Exception as e:
        logger.error(f"✗ 节点注册失败: {e}")
    
    # 2. 初始化任务管理器
    logger.info("✓ 任务管理器已初始化")
    
    # 3. 其他初始化
    # TODO: 初始化数据库、加载配置等
    
    logger.info("=" * 60)
    logger.info("✓ RPA 执行引擎启动完成")
    logger.info("=" * 60)
    
    yield  # 应用运行期间
    
    # ===== 关闭事件 =====
    logger.info("=" * 60)
    logger.info("🛑 RPA 执行引擎关闭中...")
    logger.info("=" * 60)
    
    # 1. 关闭所有活跃的 WebSocket 连接（避免 proactor transport 警告）
    try:
        await task_manager.close_all_websockets()
    except Exception as e:
        logger.error(f"关闭 WebSocket 连接时出错: {e}")
    
    # 2. 关闭浏览器实例
    try:
        from nodes.browser_nodes import close_browser
        await close_browser()
        logger.info("✓ 浏览器已关闭")
    except Exception as e:
        logger.error(f"✗ 关闭浏览器失败: {e}")
    
    # 3. 清理其他资源
    # TODO: 关闭数据库连接、停止定时任务等
    
    logger.info("✓ RPA 执行引擎已关闭")


# ==================== 创建 FastAPI 应用 ====================
app = FastAPI(
    title="RPA 执行引擎",
    description="""
    RPA（机器人流程自动化）工具后端服务
    
    ## 功能
    - 异步流程执行引擎
    - 可视化流程编辑器支持
    - 多种节点类型（浏览器、AI、文档、系统操作等）
    - 实时日志推送（WebSocket，按任务隔离）
    
    ## 使用方式
    1. 使用前端编辑器创建流程
    2. POST /api/flow/execute 提交执行任务（立即返回 task_id）
    3. 通过 WebSocket /ws/{task_id} 接收实时日志和状态更新
    4. GET /api/flow/status/{task_id} 轮询任务状态
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)


# ==================== 中间件 ====================
# CORS 配置（允许前端访问）
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",  # Vite 开发服务器
        "http://localhost:3000",  # 备用端口
        "http://localhost:4173",  # Electron
        "*",                      # 生产环境（可按需限制）
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 请求日志中间件
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """记录所有请求"""
    start_time = time.time()
    
    # 处理请求
    response = await call_next(request)
    
    # 计算耗时
    process_time = time.time() - start_time
    
    # 记录日志
    logger.info(
        f"{request.method} {request.url.path} "
        f"→ {response.status_code} ({process_time:.3f}s)"
    )
    
    return response


# ==================== 路由注册 ====================
# 注册 API 路由
app.include_router(router, prefix="/api")

# ==================== 全局异常处理 ====================
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局异常处理器"""
    logger.error(f"未处理的异常: {exc}", exc_info=True)
    
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": "服务器内部错误",
            "detail": str(exc)
        }
    )


# ==================== 根路径 ====================
@app.get("/")
async def root():
    """根路径 - API 信息"""
    return {
        "service": "RPA 执行引擎",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "endpoints": {
            "execute": "POST /api/flow/execute (异步)",
            "status": "GET /api/flow/status/{task_id}",
            "logs": "GET /api/flow/logs/{task_id}",
            "validate": "POST /api/flow/validate",
            "save": "POST /api/flow/save",
            "load": "GET /api/flow/load/{name}",
            "nodes": "GET /api/nodes",
            "websocket": "/ws/{task_id}",
        }
    }


# ==================== 启动服务 ====================
if __name__ == "__main__":
    import uvicorn
    from uvicorn import Config, Server

    # Windows 上确保使用 ProactorEventLoopPolicy（asyncio.run 会创建新循环，需要策略已设置）
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    # 启动信息
    print("\n" + "=" * 60)
    print("🚀 RPA 执行引擎")
    print("=" * 60)
    print("📍 服务地址: " + "http" + "://localhost:8000")
    print("📖 Swagger 文档: " + "http" + "://localhost:8000/docs")
    print("📖 ReDoc 文档: " + "http" + "://localhost:8000/redoc")
    print("🔧 调试模式: 开启")
    print("=" * 60 + "\n")

    config = Config(
        app="main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info",
        access_log=True,
    )
    server = Server(config)
    
    # 使用 asyncio.run 启动异步服务器
    # Server.serve() 会正确处理优雅关闭（触发 lifespan 的关闭事件）
    try:
        asyncio.run(server.serve())
    except KeyboardInterrupt:
        print("\n🛑 服务已停止")
        import os
        os._exit(0)  # 跳过解释器关闭阶段的 GC 清理
    except SystemExit:
        pass
