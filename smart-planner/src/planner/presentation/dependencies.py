from planner.application.service import PlannerApplicationService
from planner.domain.service.notification_service import NotifiationDomainService
from planner.domain.service.workflow_service import PlannerWorkflowEngine

def provide_workflow_engine() -> PlannerWorkflowEngine:
    raise NotImplementedError("PlannerWorkflowEngine이 바인딩되지 않음")

def provide_notificaion_service() -> NotifiationDomainService:
    raise NotImplementedError("NotificationDomainService가 바인딩되지 않음")

def provide_planner_service() -> PlannerApplicationService:
    raise NotImplementedError("PlannerApplicationService가 바인딩되지 않음")
