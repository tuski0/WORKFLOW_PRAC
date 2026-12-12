import json
from fastapi import APIRouter, Depends, Form, status
from planner.application.service import PlannerApplicationService
from planner.domain.enums import ApprovalAction
from planner.domain.plan import ApprovalDecision
from planner.presentation.dependencies import provide_planner_service
from shared.core.logger import get_logger
from shared.core.exceptions import BadRequestException

logger = get_logger(__file__)
router = APIRouter(prefix="/v1/slack", tags=["Slack Webhook"])

@router.post("/interactions", status_code=status.HTTP_200_OK)
async def handle_slack_interaction(
    payload: str = Form(),
    service: PlannerApplicationService = Depends(provide_planner_service),
) -> dict :
    try:
        data = json.loads(payload)
    except (TypeError, ValueError) as exc:
        raise BadRequestException("Slack payload가 올바른 JSON이 아닙니다.") from exc
    if not isinstance(data, dict):
        raise BadRequestException("Slack payload는 JSON 객체여야 합니다.")
    actions = data.get("actions", [])
    if not actions:
        return {"status" : "ignored"}
    
    try:
        action_value = json.loads(actions[0]["value"])
        thread_id = action_value.get("thread_id")
    except (TypeError, ValueError, KeyError, AttributeError, IndexError) as exc:
        raise BadRequestException("Slack 버튼 입력값이 올바르지 않습니다.") from exc
    action_str = action_value.get("action")
    if not thread_id or action_str not in tuple(ApprovalAction):
        raise BadRequestException("승인 요청의 thread_id 또는 action이 올바르지 않습니다.")
    user_name = data.get("user", {}).get("name", "관리자")
    
    logger.info("[Slack] %s님이 %s 액션 클릭 (thread: %s)", user_name, action_str, thread_id)
    decision = ApprovalDecision(action=ApprovalAction(action_str), comment=f"Slack @{user_name}에 의해 {action_str} 처리됨")
    res = await service.resume_hitl_approval(thread_id, decision)
    
    status_text = {"APPROVE": "승인 완료", "REJECT": "반려 완료", "MODIFY": "수정 요청"}[action_str]
    return {"replace_original": True, "text" : f"{status_text} (처리자 : @{user_name})\n\n*최종 일정 상태:* {res.status.value}"}
