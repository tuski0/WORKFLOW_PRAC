from contextlib import asynccontextmanager
from typing import AsyncGenerator
from mcp import ClientSession
from mcp.client.sse import sse_client
from shared.core.logger import get_logger

logger = get_logger(__file__)

class RemoteMCPSessionFactory:
    """공용 FastMCP 원격 SSE 엔드포인트 세션 생성 매니저"""

    @staticmethod
    @asynccontextmanager
    async def connect_sse(endpoint_url: str) -> AsyncGenerator[ClientSession, None]:
        logger.debug("[Remote MCP] SSE 엔드포인트 연결 시도: %s ", endpoint_url)
        async with sse_client(url=endpoint_url) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                logger.debug("[Remote MCP] SSE 핸드셰이크 완료: %s", endpoint_url)
                yield session

                

