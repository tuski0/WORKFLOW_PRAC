from marketing.domain.enums import CampaignStatus
from marketing.domain.service.workflow_service import SupervisorExecutionResult, SupervisorWorkflowEngine
from marketing.infrastructure.langgraph.workflow import build_marketing_supervisor_graph
from shared.infra.database import DatabaseManager
from shared.infra.observability import ObservabilityManager

class LangGraphMarketingSupervisorEngine(SupervisorWorkflowEngine):
    """SupervisorWorkflowEngine Protocol 포트 구현 어댑터"""
    
    def __init__(self, db_manager: DatabaseManager):
        self._db_manager = db_manager
        self._base_graph = build_marketing_supervisor_graph()
        
    async def execute_campaign(
        self,
        thread_id: str,
        concept_theme: str,
    ) -> SupervisorExecutionResult:
        handler = ObservabilityManager.get_langfuse_handler()
        
        async with self._db_manager.pool.connection() as conn:
            checkpointer = self._db_manager.get_checkpointer(conn)
            app = self._base_graph.compile(checkpointer=checkpointer)
            
            config = {
                "configurable":{"thread_id" : thread_id},
                "callbacks" : [handler],
                "metadata" : {
                    "langfuse_session_id" : thread_id,
                    "langfuse_tags" : ["seongsu_popup", "supervisor_pattern", "gpt-6-luna"],
                }
            }
            initial_state = {
                "concept_theme":concept_theme,
                "history": [],
                "next_worker": "",
                "final_output" : "",
                "iteration_count" : 0
            }
            
            output = await app.ainvoke(initial_state, config=config)
            
            return SupervisorExecutionResult(
                thread_id=thread_id,
                status=CampaignStatus.COMPLETED,
                final_output=output.get("final_output", ""),
                execution_history=output.get("history", []),
            )