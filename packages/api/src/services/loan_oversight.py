# This project was developed with assistance from AI tools.
"""Loan processing indicators shared by executive views and assistant tools."""

from datetime import UTC, datetime

from db import Application, AuditEvent, Condition
from db.enums import ApplicationStage
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..schemas.application import LoanOversight
from ..services.application import _OPEN_CONDITION_STATUSES
from ..services.audit import WORKFLOW_EVENT_TYPES


async def get_loan_oversight(
    session: AsyncSession,
    applications: list[Application],
    *,
    now: datetime | None = None,
) -> dict[int, LoanOversight]:
    """Batch load recorded milestones and outstanding conditions for visible loans."""
    if not applications:
        return {}

    now = now or datetime.now(UTC)
    application_ids = [app.id for app in applications]

    milestones = await _latest_events(session, application_ids, WORKFLOW_EVENT_TYPES)
    transitions = await _latest_events(session, application_ids, {"stage_transition"})
    condition_stmt = (
        select(
            Condition.application_id,
            func.count(),
            func.count().filter(Condition.due_date < now),
        )
        .where(
            Condition.application_id.in_(application_ids),
            Condition.status.in_(_OPEN_CONDITION_STATUSES),
        )
        .group_by(Condition.application_id)
    )
    condition_counts = {
        app_id: (open_count, overdue_count)
        for app_id, open_count, overdue_count in (await session.execute(condition_stmt)).all()
    }

    results: dict[int, LoanOversight] = {}
    for app in applications:
        milestone = milestones.get(app.id)
        transition = transitions.get(app.id)
        stage_entered_at = None
        if transition and (transition.event_data or {}).get("to_stage") == app.stage.value:
            stage_entered_at = transition.timestamp
        elif transition is None and app.stage == ApplicationStage.INQUIRY:
            stage_entered_at = app.created_at

        is_active = app.stage not in ApplicationStage.terminal_stages()
        days_in_stage = None
        if is_active and stage_entered_at:
            stage_start = stage_entered_at
            if stage_start.tzinfo is None:
                stage_start = stage_start.replace(tzinfo=UTC)
            days_in_stage = max((now - stage_start).days, 0)

        open_conditions, overdue_conditions = condition_counts.get(app.id, (0, 0))
        results[app.id] = LoanOversight(
            assigned_underwriter=app.assigned_underwriter,
            stage_entered_at=stage_entered_at,
            days_in_stage=days_in_stage,
            last_milestone=milestone.event_type if milestone else None,
            last_milestone_at=milestone.timestamp if milestone else None,
            open_conditions=open_conditions,
            overdue_conditions=overdue_conditions if is_active else 0,
        )
    return results


async def _latest_events(
    session: AsyncSession,
    application_ids: list[int],
    event_types: set[str] | frozenset[str],
) -> dict[int, AuditEvent]:
    """Pick the latest matching event for each loan with a stable tie-break."""
    ranked = (
        select(
            AuditEvent.id,
            func.row_number()
            .over(
                partition_by=AuditEvent.application_id,
                order_by=(AuditEvent.timestamp.desc(), AuditEvent.id.desc()),
            )
            .label("rank"),
        )
        .where(
            AuditEvent.application_id.in_(application_ids),
            AuditEvent.event_type.in_(sorted(event_types)),
        )
        .subquery()
    )
    stmt = select(AuditEvent).join(ranked, AuditEvent.id == ranked.c.id).where(ranked.c.rank == 1)
    return {event.application_id: event for event in (await session.scalars(stmt)).all()}
