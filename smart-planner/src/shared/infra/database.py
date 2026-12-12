from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool
from shared.core.config import settings
from shared.core.logger import get_logger

logger = get_logger(__file__)

class DatabaseManager:
    """애플리케이션 전역 PostgreSQL 연결 풀 및 LangGraph 체크포인터 팩토리"""
    def __init__ (self):
        # postgresql+psycopg:// DSN을 기본 postgresql:// 형식으로 정규화
        self.db_url = settings.DATABASE_URL.replace("postgresql+psycopg://", "postgresql://")
        self.pool: AsyncConnectionPool | None = None

    async def initialize(self) -> None:
        logger.info("[DB] 전역 PostgreSQL 풀 초기화 시작")
        self.pool = AsyncConnectionPool(
            conninfo=self.db_url,
            open=False,
            max_size=20,
            kwargs={"autocommit": True},
        )
        await self.pool.open()

        # 체크포인트 저장용 전역 테이블 셋업 (checkpoints, checkpoint_blobs, checkpoint_writes)
        async with self.pool.connection() as conn:
            saver = AsyncPostgresSaver(conn)
            await saver.setup()
        logger.info("[DB] PostgresSaver 테이블 마이그레이션")

    async def close(self) -> None:
        if self.pool:
            await self.pool.close()
            logger.info("[DB] 전역 PostgreSQL 풀 종료 완료")

    def get_checkpointer(self, conn) -> AsyncPostgresSaver:
        return AsyncPostgresSaver(conn)

db_manager = DatabaseManager()
