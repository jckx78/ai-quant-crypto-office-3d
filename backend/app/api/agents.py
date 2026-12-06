"""AI Agent live status and historical evaluation endpoints."""

from __future__ import annotations

import json
from typing import List, Optional

from fastapi import APIRouter, Query, Request
from sqlalchemy import desc, select

from app.agents.quant_agents import AgentPipelineOrchestrator
from app.db.database import AsyncSessionLocal
from app.db.models import AgentEvaluationDB
from app.models.trading import AgentLiveState, AgentResult, AgentStatus

router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.get("/live", response_model=List[AgentLiveState])
async def get_live_agents(request: Request) -> List[AgentLiveState]:
    orchestrator: AgentPipelineOrchestrator = request.app.state.orchestrator
    return orchestrator.get_all_live_states()


@router.get("/history", response_model=List[AgentResult])
async def get_agent_history(
    request: Request,
    agent_id: Optional[str] = Query(default=None),
    limit: int = Query(default=80, ge=1, le=300),
) -> List[AgentResult]:
    async with AsyncSessionLocal() as session:
        stmt = select(AgentEvaluationDB).order_by(desc(AgentEvaluationDB.created_at)).limit(limit)
        if agent_id:
            stmt = stmt.where(AgentEvaluationDB.agent_id == agent_id.upper())
        rows = (await session.scalars(stmt)).all()

    if rows:
        return [
            AgentResult(
                agent_id=r.agent_id,
                agent_name=r.agent_name,
                role="",
                symbol=r.symbol,
                status=AgentStatus(r.status),
                task_summary=r.task_summary,
                decision=r.decision,
                metrics=json.loads(r.metrics_json) if r.metrics_json else {},
                rejection_reason=r.rejection_reason,
                timestamp=r.created_at,
            )
            for r in rows
        ]

    orchestrator: AgentPipelineOrchestrator = request.app.state.orchestrator
    history = orchestrator.history
    if agent_id:
        history = [h for h in history if h.agent_id == agent_id.upper()]
    return history[:limit]
