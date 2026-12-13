from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent_execution_trace import AgentExecutionTrace
from app.models.ticket_triage import TicketTriageResult


class TriageRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_trace(self, trace: AgentExecutionTrace) -> AgentExecutionTrace:
        self.db.add(trace)
        self.db.commit()
        self.db.refresh(trace)
        return trace

    def complete_trace(
        self,
        trace: AgentExecutionTrace,
        *,
        status: str,
        latency_ms: int,
        attempt_count: int,
        error_code: str | None,
        response_metadata: dict[str, object] | None,
    ) -> AgentExecutionTrace:
        trace.status = status
        trace.completed_at = datetime.now(timezone.utc)
        trace.latency_ms = latency_ms
        trace.attempt_count = attempt_count
        trace.error_code = error_code
        trace.response_metadata = response_metadata
        self.db.commit()
        self.db.refresh(trace)
        return trace

    def create_result(self, result: TicketTriageResult) -> TicketTriageResult:
        self.db.add(result)
        self.db.commit()
        self.db.refresh(result)
        return result

    def get_latest(
        self,
        tenant_id: UUID,
        ticket_id: UUID,
    ) -> TicketTriageResult | None:
        statement = (
            select(TicketTriageResult)
            .where(
                TicketTriageResult.tenant_id == tenant_id,
                TicketTriageResult.ticket_id == ticket_id,
            )
            .order_by(
                TicketTriageResult.created_at.desc(),
                TicketTriageResult.id.desc(),
            )
            .limit(1)
        )
        return self.db.scalar(statement)
