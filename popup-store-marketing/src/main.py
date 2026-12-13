from contextlib import asynccontextmanager
from fastapi import FastAPI
from marketing.presentation.routers.v1.router import router as marketing_router
from planner.presentation.routers.v1.router import router as planner_router
from planner.presentation.routers.v1.slack_router import router as slack_router
from shared.core.exception_handler import register_exception_handlers
from shared.core.logger import get_logger
from wiring import init_infrastructure, shutdown_infrastructure, wire_dependencies

logger = get_logger("main")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("애플리케이션 시작 : 전역 인프라 및 체크포인터 초기화...")
    await init_infrastructure()
    yield
    logger.info("애플리케이션 종료: 리소스 해제..")
    await shutdown_infrastructure()
    
app = FastAPI(
    title="워크플로우 오케스트레이션 실습",
    version="1.0.0",
    lifespan=lifespan
)

register_exception_handlers(app)

# 의존성 조립 및 라우터 등록
wire_dependencies(app)

# 라우터 등록
app.include_router(planner_router)
app.include_router(slack_router)
app.include_router(marketing_router)