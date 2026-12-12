"""Chapter 05 exercise 1: run with PYTHONPATH=src uv run --locked python -m unittest discover -s tests."""

import asyncio
import importlib.util
import json
import sys
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from main import app
from planner.infrastructure.langgraph.engine import LangGraphPlannerEngine
from wiring import planner


class PlannerSmokeTests(unittest.TestCase):
    def setUp(self):
        saver = InMemorySaver()

        @asynccontextmanager
        async def connection():
            yield object()

        db = SimpleNamespace(
            pool=SimpleNamespace(connection=connection),
            get_checkpointer=lambda _: saver,
        )
        self.notify = AsyncMock(return_value=True)
        self.model = Mock()
        self.model.bind_tools.return_value = self.model
        self.model.invoke.side_effect = lambda _: AIMessage(content="테스트 여행 일정")
        patches = (
            patch.object(planner, "workflow_adapter", LangGraphPlannerEngine(db)),
            patch.object(planner, "slack_mcp_adapter", SimpleNamespace(send_approval_request=self.notify)),
            patch("main.init_infrastructure", new_callable=AsyncMock),
            patch("main.shutdown_infrastructure", new_callable=AsyncMock),
            patch("planner.infrastructure.langgraph.engine.ObservabilityManager.get_langfuse_handler", return_value=None),
            patch("planner.infrastructure.langgraph.nodes.get_llm", return_value=self.model),
        )
        for context in patches:
            self.enterContext(context)
        self.client = self.enterContext(TestClient(app))

    def create(self, thread_id="test-trip", budget=250_000):
        result = self.client.post("/v1/planner/plans", json={
            "thread_id": thread_id, "city": "Gangneung",
            "max_budget": budget, "prompt": "당일치기 일정",
        })
        self.assertEqual(result.status_code, 201, result.text)
        return result.json()["data"]

    def test_openapi_and_validation(self):
        spec = self.client.get("/openapi.json")
        self.assertEqual(spec.status_code, 200)
        self.assertIn("/v1/planner/plans/{thread_id}/rollback", spec.json()["paths"])
        self.assertEqual(self.client.post("/v1/planner/plans", json={}).status_code, 422)

    def test_create_waits_and_slack_approval_resumes(self):
        data = self.create()
        self.assertEqual(data["status"], "WAITING_APPROVAL")
        self.assertTrue(data["is_interrupted"])
        self.notify.assert_awaited_once_with(
            thread_id="test-trip", city="Gangneung", max_budget=250_000, plan_summary="테스트 여행 일정",
        )
        value = json.dumps({"thread_id": "test-trip", "action": "APPROVE"})
        result = self.client.post("/v1/slack/interactions", data={
            "payload": json.dumps({"actions": [{"value": value}], "user": {"name": "test"}}),
        })
        self.assertEqual(result.status_code, 200, result.text)
        self.assertIn("CONFIRMED", result.json()["text"])

    def test_manual_approve_preserves_plan_and_repeat_is_400(self):
        self.create()
        path = "/v1/planner/plans/test-trip/approval"
        response = self.client.post(path, json={"action": "APPROVE"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["data"]["current_plan"], "테스트 여행 일정")
        self.assertEqual(self.client.post(path, json={"action": "APPROVE"}).status_code, 400)

    def test_manual_modify_uses_override_budget(self):
        self.create()
        result = self.client.post("/v1/planner/plans/test-trip/approval", json={
            "action": "MODIFY", "comment": "예산을 낮춰줘", "override_budget": 100_000,
        })
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["data"]["status"], "CONFIRMED")

    def test_reject_is_not_confirmed(self):
        self.create()
        result = self.client.post("/v1/planner/plans/test-trip/approval", json={"action": "REJECT"})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["data"]["status"], "REJECTED")

    def test_low_budget_rain_still_requires_approval(self):
        self.model.invoke.side_effect = [
            AIMessage(content="", tool_calls=[{
                "name": "get_weather_mcp_tool", "args": {"city": "Gangneung"}, "id": "rain-check",
            }]),
            AIMessage(content="테스트 실내 일정"),
        ]

        @asynccontextmanager
        async def fake_sse(_):
            yield SimpleNamespace(call_tool=AsyncMock(return_value=SimpleNamespace(
                content=[SimpleNamespace(text=json.dumps({"is_rainy": True, "condition": "RAIN"}))],
            )))

        with patch("planner.infrastructure.langgraph.tools.RemoteMCPSessionFactory.connect_sse", fake_sse):
            data = self.create(budget=100_000)
        self.assertEqual(data["status"], "WAITING_APPROVAL")
        self.notify.assert_awaited_once()

    def test_low_budget_without_interrupt_returns_plan(self):
        data = self.create(budget=100_000)
        self.assertEqual(data["status"], "CONFIRMED")
        self.notify.assert_not_awaited()

    def test_rollback_forks_from_checkpoint(self):
        self.create(budget=100_000)
        path = "/v1/planner/plans/test-trip/rollback"
        result = self.client.post(path, json={"steps_back": 1, "override_instruction": "새 일정"})
        self.assertEqual(result.status_code, 200, result.text)
        data = result.json()["data"]
        self.assertTrue(data["metadata"]["restored_checkpoint_id"])
        self.assertEqual(data["forked_plan"], "테스트 여행 일정")
        self.assertEqual(self.model.invoke.call_args.args[0][-1].content, "새 일정")
        self.assertEqual(self.client.post(path, json={
            "steps_back": 99, "override_instruction": "새 일정",
        }).status_code, 400)

    def test_invalid_slack_action_is_400(self):
        result = self.client.post("/v1/slack/interactions", data={
            "payload": json.dumps({"actions": [{"value": "{}"}]}),
        })
        self.assertEqual(result.status_code, 400)


class WeatherToolTests(unittest.TestCase):
    def test_weather_decodes_forecast_probability(self):
        path = Path(__file__).resolve().parents[2] / "mcp-server/src/tools/weather.py"
        spec = importlib.util.spec_from_file_location("exercise_weather", path)
        weather = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(weather)
        mcp = SimpleNamespace(tool=lambda: lambda fn: setattr(self, "weather_tool", fn) or fn)
        weather.register_weather_tools(mcp)
        geocode = Mock()
        geocode.json.return_value = {"results": [{"latitude": 37.75, "longitude": 128.9, "name": "Gangneung"}]}
        forecast = Mock()
        forecast.json.return_value = {"hourly": {"precipitation_probability": [None, 72, 30]}}
        client = AsyncMock()
        client.get.side_effect = [geocode, forecast]
        client.__aenter__.return_value = client
        with patch.object(weather.httpx, "AsyncClient", return_value=client):
            result = asyncio.run(self.weather_tool("Gangneung"))
        self.assertEqual(result["condition"], "RAIN")
        self.assertEqual(result["rain_probability"], 72)
        self.assertEqual(client.get.await_args.kwargs["params"]["latitude"], 37.75)
        self.assertEqual(client.get.await_args.kwargs["params"]["longitude"], 128.9)
