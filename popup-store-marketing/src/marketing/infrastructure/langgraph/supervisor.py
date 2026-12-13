from typing import Literal
from pydantic import BaseModel, Field
from marketing.domain.state import MarketingTeamState
from shared.core.logger import get_logger
from shared.infra.llm import get_llm

logger = get_logger(__file__)

class MarketingSupervisorDecisionSchema(BaseModel):
    next_worker: Literal["trend_researcher", "copywriter", "FINISH"] = Field(
        description="다음에 작업을 수행할 팀원 이름이거나, 모든 산출물이 만족되면 'FINISH'를 선택합니다."
    )
    reasoning: str = Field(description="팀장으로서 해당 결정을 내린 근거")
    
def marketing_supervisor_node(state: MarketingTeamState) -> dict:
    """프로젝트 진행 상태를 검토하고 업무를 동적으로 배분하는 마케팅 팀장 노드"""
    llm = get_llm()
    structured_llm = llm.with_structured_output(MarketingSupervisorDecisionSchema) 
    
    history_context = "\n".join(state.get("history", []))
    prompt = f"""
        당신은 성수동 팝업스토어 런칭 TF의 마케팅 팀장(Supervisor)입니다.
        목표 팝업 컨셉: {state['concept_theme']}
        
        [업무 지시 기준]:
        1. '성수 트렌드 분석'이 없으면 'trend_researcher'에게 조사를 지시하세요.
        2. 트렌드 조사는 완료되었으나 '바이럴 카피 기획'이 없으면 'copywriter'에게 작성을 지시하세요.
        3. 인스타 카피와 슬로건까지 완성되었으면 'FINISH'를 선택하여 기획을 마감하세요
    """
    
    decision: MarketingSupervisorDecisionSchema = structured_llm.invoke(prompt)
    logger.info("[Marketing Supervisor] 팀장 판단: next_worker=%s (이유 : %s)", decision.next_worker, decision.reasoning)
    
    return {
        "next_worker" : decision.next_worker,
        "iteration_count": state.get("iteration_count", 0) + 1,
    }
    