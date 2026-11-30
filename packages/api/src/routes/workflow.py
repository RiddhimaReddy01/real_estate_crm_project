"""Direct staff handoffs and application review."""

import asyncio
import json
from datetime import datetime
from typing import Annotated

from db import Application, AuditEvent, Condition, Document, get_db
from db.enums import ApplicationStage, ConditionSeverity, ConditionStatus, UserRole
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..agents.mind_integration import get_mind_tools, remember
from ..middleware.auth import CurrentUser, require_roles
from ..schemas.auth import UserContext
from ..services.application import get_application
from ..services.audit import write_audit_event
from ..services.completeness import check_underwriting_readiness
from ..services.condition import clear_condition
from ..services.scope import apply_data_scope
from ..services.staff_directory import StaffMember, get_staff_member, list_staff

router = APIRouter()
_REVIEW_STAGES = {ApplicationStage.APPLICATION, ApplicationStage.PROCESSING}


class HandoffRequest(BaseModel):
    staff_id: str = Field(min_length=1, max_length=255)


class HandoffEvent(BaseModel):
    id: int
    timestamp: datetime
    from_role: str
    from_name: str | None
    to_role: str
    to_name: str
    action: str | None


class DocumentRequest(BaseModel):
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]


@router.get(
    "/staff/{role}",
    response_model=list[StaffMember],
    dependencies=[Depends(require_roles(UserRole.BORROWER, UserRole.LOAN_OFFICER, UserRole.ADMIN))],
)
async def staff_directory(role: UserRole, user: CurrentUser) -> list[StaffMember]:
    if user.role == UserRole.BORROWER and role != UserRole.LOAN_OFFICER:
        raise HTTPException(404, "Staff role not found.")
    return await list_staff(role)


async def _require_application(
    session: AsyncSession, user: UserContext, application_id: int
) -> Application:
    app = await get_application(session, user, application_id)
    if app is None:
        raise HTTPException(404, "Application not found.")
    return app


async def _lock_application(
    session: AsyncSession, user: UserContext, application_id: int
) -> Application:
    stmt = (
        select(Application).where(Application.id == application_id).with_for_update(of=Application)
    )
    result = await session.execute(apply_data_scope(stmt, user.data_scope, user))
    app = result.scalar_one_or_none()
    if app is None:
        raise HTTPException(404, "Application not found.")
    return app


async def _handoff_events(session: AsyncSession, application_id: int) -> list[HandoffEvent]:
    events = await session.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.application_id == application_id,
            AuditEvent.event_type == "application_handoff",
        )
        .order_by(AuditEvent.id)
    )
    history = []
    for event in events:
        details = event.event_data or {}
        if details.get("to_role") and details.get("to_name"):
            history.append(
                HandoffEvent(
                    id=event.id,
                    timestamp=event.timestamp,
                    from_role=details.get("from_role") or event.user_role or "staff",
                    from_name=details.get("from_name"),
                    to_role=details["to_role"],
                    to_name=details["to_name"],
                    action=details.get("action"),
                )
            )
    return history


async def _open_document_requests(session: AsyncSession, application_id: int) -> list[str]:
    request_ids = select(AuditEvent.event_data["condition_id"].as_integer()).where(
        AuditEvent.application_id == application_id,
        AuditEvent.event_type == "document_request",
    )
    result = await session.scalars(
        select(Condition.description)
        .where(
            Condition.application_id == application_id,
            Condition.id.in_(request_ids),
            Condition.status.notin_({ConditionStatus.CLEARED, ConditionStatus.WAIVED}),
        )
        .order_by(Condition.id)
    )
    return list(result)


@router.get(
    "/applications/{application_id}/history",
    response_model=list[HandoffEvent],
    dependencies=[
        Depends(
            require_roles(
                UserRole.BORROWER,
                UserRole.LOAN_OFFICER,
                UserRole.UNDERWRITER,
                UserRole.ADMIN,
            )
        )
    ],
)
async def handoff_history(
    application_id: int, user: CurrentUser, session: AsyncSession = Depends(get_db)
):
    await _require_application(session, user, application_id)
    return await _handoff_events(session, application_id)


def handoff_note(application_id: int, action: str) -> str:
    """Build the exact sanitized message eligible for retrieval from MIND."""
    return f"Application #{application_id} workflow milestone: {action}."


@router.post(
    "/applications/{application_id}/transfer",
    response_model=StaffMember,
    dependencies=[Depends(require_roles(UserRole.LOAN_OFFICER))],
)
async def transfer_loan(
    application_id: int,
    body: HandoffRequest,
    user: CurrentUser,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_db),
) -> StaffMember:
    await _require_application(session, user, application_id)
    member = await get_staff_member(UserRole.LOAN_OFFICER, body.staff_id)
    if member.id == user.user_id:
        raise HTTPException(422, "Select a different loan officer.")
    app = await _lock_application(session, user, application_id)
    if app.stage not in _REVIEW_STAGES:
        raise HTTPException(409, "A loan can only be transferred during loan officer review.")
    app.assigned_to = member.id
    await write_audit_event(
        session,
        event_type="application_handoff",
        user_id=user.user_id,
        user_role=user.role.value,
        application_id=application_id,
        event_data={
            "action": "officer_transfer",
            "from_role": user.role.value,
            "from_name": user.name,
            "to_role": UserRole.LOAN_OFFICER.value,
            "to_user_id": member.id,
            "to_name": member.name,
        },
    )
    await session.commit()
    background_tasks.add_task(
        remember,
        handoff_note(application_id, "officer transfer"),
        tags=["application", str(application_id)],
    )
    return member


@router.post(
    "/applications/{application_id}/underwriter",
    response_model=StaffMember,
    dependencies=[Depends(require_roles(UserRole.LOAN_OFFICER))],
)
async def send_to_underwriter(
    application_id: int,
    body: HandoffRequest,
    user: CurrentUser,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_db),
) -> StaffMember:
    await _require_application(session, user, application_id)
    member = await get_staff_member(UserRole.UNDERWRITER, body.staff_id)
    app = await _lock_application(session, user, application_id)
    if app.stage == ApplicationStage.UNDERWRITING and app.assigned_underwriter == member.id:
        return member
    readiness = await check_underwriting_readiness(
        session, user, application_id, allow_processing=True
    )
    if readiness is None:
        raise HTTPException(404, "Application not found.")
    if not readiness["is_ready"]:
        raise HTTPException(409, " ".join(readiness["blockers"]))
    requests = await _open_document_requests(session, application_id)
    if requests:
        raise HTTPException(
            409, "Resolve these borrower requests before sending: " + "; ".join(requests)
        )

    # Validate readiness in the same transaction as the stage changes and assignment.
    next_stages = [ApplicationStage.UNDERWRITING]
    if app.stage == ApplicationStage.APPLICATION:
        next_stages.insert(0, ApplicationStage.PROCESSING)
    for next_stage in next_stages:
        previous = app.stage
        if next_stage not in ApplicationStage.valid_transitions().get(previous, ()):
            raise HTTPException(409, "The loan stage changed. Refresh and try again.")
        app.stage = next_stage
        await write_audit_event(
            session,
            event_type="stage_transition",
            user_id=user.user_id,
            user_role=user.role.value,
            application_id=application_id,
            event_data={
                "from_stage": previous.value,
                "to_stage": next_stage.value,
            },
        )
    app.assigned_underwriter = member.id
    await write_audit_event(
        session,
        event_type="application_handoff",
        user_id=user.user_id,
        user_role=user.role.value,
        application_id=application_id,
        event_data={
            "action": "underwriter_assignment",
            "from_role": user.role.value,
            "from_name": user.name,
            "to_role": UserRole.UNDERWRITER.value,
            "to_user_id": member.id,
            "to_name": member.name,
        },
    )
    await session.commit()
    background_tasks.add_task(
        remember,
        handoff_note(application_id, "underwriter assignment"),
        tags=["application", str(application_id)],
    )
    return member


@router.post(
    "/applications/{application_id}/document-requests",
    status_code=201,
    dependencies=[Depends(require_roles(UserRole.LOAN_OFFICER))],
)
async def request_document(
    application_id: int,
    body: DocumentRequest,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> dict:
    app = await _lock_application(session, user, application_id)
    if app.stage not in _REVIEW_STAGES:
        raise HTTPException(409, "Documents can be requested during loan officer review.")
    condition = Condition(
        application_id=application_id,
        description=body.description,
        severity=ConditionSeverity.PRIOR_TO_APPROVAL,
        status=ConditionStatus.OPEN,
        issued_by=user.user_id,
        iteration_count=0,
    )
    session.add(condition)
    await session.flush()
    await write_audit_event(
        session,
        event_type="document_request",
        user_id=user.user_id,
        user_role=user.role.value,
        application_id=application_id,
        event_data={"condition_id": condition.id},
    )
    await session.commit()
    return {"message": "Document request added to the borrower dashboard."}


@router.post(
    "/applications/{application_id}/document-requests/{condition_id}/resolve",
    dependencies=[Depends(require_roles(UserRole.LOAN_OFFICER))],
)
async def resolve_document_request(
    application_id: int,
    condition_id: int,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> dict:
    app = await _lock_application(session, user, application_id)
    if app.stage not in _REVIEW_STAGES:
        raise HTTPException(409, "Document requests can be resolved during loan officer review.")
    result = await session.scalar(
        select(AuditEvent.id)
        .where(
            AuditEvent.application_id == application_id,
            AuditEvent.event_type == "document_request",
            AuditEvent.event_data["condition_id"].as_integer() == condition_id,
        )
        .limit(1)
    )
    if result is None:
        raise HTTPException(404, "Document request not found.")
    condition = await clear_condition(session, user, application_id, condition_id)
    if condition is None:
        raise HTTPException(404, "Document request not found.")
    if "error" in condition:
        raise HTTPException(409, condition["error"])
    return {"message": "Document request resolved."}


@router.get(
    "/applications/{application_id}/summary",
    dependencies=[Depends(require_roles(UserRole.LOAN_OFFICER))],
)
async def review_summary(
    application_id: int, user: CurrentUser, session: AsyncSession = Depends(get_db)
) -> dict:
    app = await _require_application(session, user, application_id)
    documents = await session.scalars(
        select(Document)
        .where(Document.application_id == app.id)
        .options(
            selectinload(Document.extractions),
        )
        .order_by(Document.id)
    )
    line_items = []
    safe_fields = {
        "gross_pay",
        "net_pay",
        "ytd_gross_pay",
        "wages",
        "ending_balance",
        "average_balance",
        "purchase_price",
        "earnest_money",
        "adjusted_gross_income",
        "coverage_amount",
    }
    for document in documents:
        amounts = [
            f"{item.field_name.replace('_', ' ')} {item.field_value}"
            for item in document.extractions
            if item.field_name in safe_fields
            and item.field_value
            and set(item.field_value) <= set("0123456789$ .,-")
            and len(item.field_value) <= 24
        ]
        description = f"{document.doc_type.value.replace('_', ' ').capitalize()} ({document.status.value.replace('_', ' ')})"
        line_items.append(f"{description}: {', '.join(amounts)}" if amounts else description)
    readiness = (
        await check_underwriting_readiness(session, user, application_id, allow_processing=True)
        if app.stage in _REVIEW_STAGES
        else None
    )
    history = await _handoff_events(session, application_id)
    requests = await _open_document_requests(session, application_id)
    summary = [
        f"Application #{application_id} is in {app.stage.value.replace('_', ' ')}.",
        f"Requested loan: ${app.loan_amount:,.2f}."
        if app.loan_amount is not None
        else "Loan amount is missing.",
        *(line_items or ["No documents on file."]),
        *(
            [f"Underwriting readiness: {item}" for item in readiness["blockers"]]
            if readiness
            else []
        ),
        *(["Outstanding document requests: " + "; ".join(requests)] if requests else []),
    ]
    memory = next((tool for tool in get_mind_tools() if tool.name == "mind_remember"), None)
    confirmed = []
    if memory is not None:
        try:
            records = await asyncio.wait_for(
                memory.ainvoke(
                    {
                        "action": "search",
                        "query": f"Application #{application_id} workflow milestone",
                        "limit": 10,
                    }
                ),
                timeout=8,
            )
            serialized = json.dumps(records, default=str)
            # Only surface exact milestones which also match this application's audit trail.
            for event in history:
                if event.action in {
                    "borrower_submission",
                    "officer_transfer",
                    "underwriter_assignment",
                }:
                    note = handoff_note(application_id, event.action.replace("_", " "))
                    if note in serialized and note not in confirmed:
                        confirmed.append(note)
        except Exception:
            # Local evidence remains available if MIND cannot answer.
            pass
    return {"lines": summary, "mind_notes": confirmed}
