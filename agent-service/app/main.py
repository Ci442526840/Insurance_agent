import uvicorn
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.core.exceptions import ApplicationError

# 初始化日志系统
configure_logging(settings.logging.level)
logger = get_logger(__name__)


# 初始化生命周期函数
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"【{settings.app.name}】应用启动中...")
    from app.infra.database import check_database, close_database
    from app.infra.checkpointer import close_checkpointer, init_checkpointer
    # from app.agents.insurance_advisor import init_insurance_agent
    from app.agents.orchestrator import init_orchestrator

    from app.rag import close_rag
    try:
        # 1.检查业务数据库
        await check_database()
        # 2.初始化checkpointer
        checkpointer = await init_checkpointer()
        # 3.初始化保险顾问Agent
        app.state.agent = await init_orchestrator(checkpointer)
        yield
    finally:
        logger.info("应用关闭中... ")
        # 4.关闭rag
        close_rag()
        # 5.关闭checkpointer
        await close_checkpointer()
        # 6.关闭数据库连接
        await close_database()



app = FastAPI(
    title=settings.app.name,
    debug=settings.app.debug,
    lifespan=lifespan,
)

from app.modules.auth.router import router as auth_router
from app.modules.product.router import router as product_router
from app.modules.chat_threads.router import router as chat_thread_router
from app.modules.chat.router import router as chat_router
from app.modules.insurance_plan.router import router as insurance_plan_router
from app.modules.policy.router import router as policy_router
from app.modules.claim.router import router as claim_router
from app.modules.claim.router import claim_guide_router

app.include_router(auth_router)
app.include_router(product_router)
app.include_router(chat_thread_router)
app.include_router(chat_router)
app.include_router(insurance_plan_router)
app.include_router(policy_router)
app.include_router(claim_router)
app.include_router(claim_guide_router)


@app.get("/health", summary="健康检测接口")
async def health_check() -> dict[str, str]:
    logger.info("执行健康检查")
    return {"status": "ok"}


# 统一处理异常信息，发现是ChatThreadNotFoundError，返回对应的错误状态码和错误信息
@app.exception_handler(ApplicationError)
def handle_exception(request: Request, exc: ApplicationError):
    logger.error(f"处理异常, 请求路径: {request.url}, 异常信息: {exc}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.code,
            "message": exc.message
        }
    )


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.app.host,
        port=settings.app.port,
        reload=False,
        loop="asyncio:SelectorEventLoop" if sys.platform == "win32" else "auto",
    )
