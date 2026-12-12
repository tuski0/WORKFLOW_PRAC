# 스마트 여행 플래너

KANT Chapter 05 실습 1. FastAPI가 LangGraph 일정 생성·승인·롤백을 연결합니다.

## 실행

1. PostgreSQL과 실습용 데이터베이스를 준비하고 `.env`의 `DATABASE_URL`을 확인합니다.
2. 다른 터미널의 `mcp-server`에서 `MCP_HOST=127.0.0.1 uv run python src/server.py`를 실행합니다.
3. `smart-planner`의 `REMOTE_MCP_SSE_URL`을 MCP 서버의 `/sse` 주소에 맞추고, 교안의 모델과 Langfuse 설정을 채웁니다.
4. 이 폴더에서 실행하고 `http://127.0.0.1:8000/docs`를 엽니다.

```bash
uv run --locked uvicorn main:app --app-dir src --host 127.0.0.1 --port 8000
```

Slack 상호작용 엔드포인트는 교안의 로컬 모의 호출용입니다. 서명 검증 없이 공개망에 노출하지 않습니다.

## 자동 테스트

```bash
uv run --locked python -m unittest discover -s tests -v
```

실제 FastAPI 라우터와 LangGraph를 실행하되, 체크포인트는 메모리에 저장하고 모델·Slack 전송·Langfuse는 테스트용 대역을 사용합니다.
