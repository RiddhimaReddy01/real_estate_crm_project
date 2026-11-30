"""Direct, authenticated actions for underwriting review and demo closing."""

from datetime import UTC, datetime
from typing import Literal

from db import Application, get_db
from db.enums import ApplicationStage, ConditionSeverity, UserRole
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..agents.compliance_check_tool import run_compliance_check
from ..middleware.auth import CurrentUser, require_roles
from ..services.audit import write_audit_event
from ..services.condition import (
    clear_condition,
    get_outstanding_count,
    issue_condition,
    link_document_to_condition,
)
from ..services.decision import check_compliance_gate, render_decision
from ..services.disclosure import DISCLOSURE_BY_ID, get_disclosure_status
from ..services.scope import apply_data_scope

router = APIRouter()
_REVIEW_ROLES = [Depends(require_roles(UserRole.UNDERWRITER, UserRole.ADMIN))]
_BORROWER_ROLES = [Depends(require_roles(UserRole.BORROWER))]
_CLOSING_STAFF = [
    Depends(require_roles(UserRole.LOAN_OFFICER, UserRole.UNDERWRITER, UserRole.ADMIN)),
]


class ConditionRequest(BaseModel):
    description: str = Field(min_length=1, max_length=2000)
    severity: ConditionSeverity


class EvidenceRequest(BaseModel):
    document_id: int = Field(gt=0)


class DecisionRequest(BaseModel):
    decision: Literal["approve", "deny", "suspend"]
    rationale: str = Field(min_length=1, max_length=2000)
    confirmed: Literal[True]
    denial_reasons: list[str] | None = None


class SignRequest(BaseModel):
    accepted: Literal[True]


async def _application(
    session: AsyncSession,
    user: CurrentUser,
    application_id: int,
    *,
    lock: bool = True,
) -> Application:
    query = select(Application).where(Application.id == application_id)
    query = apply_data_scope(query, user.data_scope, user)
    if lock:
        query = query.with_for_update(of=Application)
    result = await session.execute(query)
    app = result.unique().scalar_one_or_none()
    if app is None:
        raise HTTPException(404, "Application not found")
    return app


def _action_result(result: dict | None, missing: str) -> dict:
    if result is None:
        raise HTTPException(404, missing)
    if "error" in result:
        raise HTTPException(409, result["error"])
    return result


@router.post("/{application_id}/closing/compliance", dependencies=_REVIEW_ROLES)
async def run_review_compliance(
    application_id: int, user: CurrentUser, session: AsyncSession = Depends(get_db)
):
    app = await _application(session, user, application_id, lock=False)
    if app.stage != ApplicationStage.UNDERWRITING:
        raise HTTPException(409, "Run the compliance checks during underwriting.")
    await run_compliance_check(application_id, "ALL", user)
    return {"application_id": application_id}


@router.post("/{application_id}/closing/decision", dependencies=_REVIEW_ROLES)
async def confirm_review_decision(
    application_id: int,
    body: DecisionRequest,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    await _application(session, user, application_id)
    rationale = body.rationale.strip()
    if not rationale:
        raise HTTPException(422, "Enter a rationale for the decision.")
    if body.decision == "approve":
        gate = await check_compliance_gate(session, application_id)
        if gate:
            raise HTTPException(409, gate)
    return _action_result(
        await render_decision(
            session,
            user,
            application_id,
            body.decision,
            rationale,
            denial_reasons=[
                reason.strip() for reason in body.denial_reasons or [] if reason.strip()
            ],
            record_handoff=True,
        ),
        "Application not found",
    )


@router.post("/{application_id}/conditions", dependencies=_REVIEW_ROLES, status_code=201)
async def create_review_condition(
    application_id: int,
    body: ConditionRequest,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    await _application(session, user, application_id)
    if not body.description.strip():
        raise HTTPException(422, "Enter a description for the borrower.")
    return _action_result(
        await issue_condition(
            session, user, application_id, body.description.strip(), body.severity
        ),
        "Application not found",
    )


@router.post("/{application_id}/conditions/{condition_id}/clear", dependencies=_REVIEW_ROLES)
async def clear_review_condition(
    application_id: int,
    condition_id: int,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    await _application(session, user, application_id)
    return _action_result(
        await clear_condition(session, user, application_id, condition_id),
        "Condition not found",
    )


@router.post("/{application_id}/conditions/{condition_id}/evidence", dependencies=_BORROWER_ROLES)
async def attach_condition_evidence(
    application_id: int,
    condition_id: int,
    body: EvidenceRequest,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    await _application(session, user, application_id)
    return _action_result(
        await link_document_to_condition(
            session,
            user,
            application_id,
            condition_id,
            body.document_id,
        ),
        "Condition or document not found",
    )


@router.post(
    "/{application_id}/disclosures/{disclosure_id}/acknowledge", dependencies=_BORROWER_ROLES
)
async def acknowledge_review_disclosure(
    application_id: int,
    disclosure_id: str,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    await _application(session, user, application_id)
    disclosure = DISCLOSURE_BY_ID.get(disclosure_id)
    if disclosure is None:
        raise HTTPException(404, "Disclosure not found")
    existing = await get_disclosure_status(session, application_id)
    if disclosure_id not in existing["acknowledged"]:
        await write_audit_event(
            session,
            event_type="disclosure_acknowledged",
            user_id=user.user_id,
            user_role=user.role.value,
            application_id=application_id,
            event_data={"disclosure_id": disclosure_id, "label": disclosure["label"]},
        )
        await session.commit()
    return {"disclosure_id": disclosure_id, "acknowledged": True}


@router.post("/{application_id}/closing/sign", dependencies=_BORROWER_ROLES)
async def sign_loan(
    application_id: int,
    body: SignRequest,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
):
    app = await _application(session, user, application_id)
    if app.stage in {ApplicationStage.SIGNED, ApplicationStage.CLOSED}:
        return {"application_id": application_id, "stage": app.stage.value}
    if app.stage != ApplicationStage.CLEAR_TO_CLOSE:
        raise HTTPException(409, "The loan must be clear to close before signing.")
    if await get_outstanding_count(session, application_id):
        raise HTTPException(
            409, "Underwriting must clear the outstanding conditions before signing."
        )
    disclosures = await get_disclosure_status(session, application_id)
    if not disclosures["all_acknowledged"]:
        labels = [DISCLOSURE_BY_ID[item]["label"] for item in disclosures["pending"]]
        raise HTTPException(409, "Acknowledge the remaining disclosures: " + ", ".join(labels))

    app.stage = ApplicationStage.SIGNED
    await write_audit_event(
        session,
        event_type="stage_transition",
        user_id=user.user_id,
        user_role=user.role.value,
        application_id=application_id,
        event_data={
            "from_stage": "clear_to_close",
            "to_stage": "signed",
            "simulated_signature": True,
        },
    )
    await session.commit()
    return {"application_id": application_id, "stage": "signed"}


@router.post("/{application_id}/closing/close", dependencies=_CLOSING_STAFF)
async def close_signed_loan(
    application_id: int, user: CurrentUser, session: AsyncSession = Depends(get_db)
):
    app = await _application(session, user, application_id)
    if app.stage == ApplicationStage.CLOSED:
        return {"application_id": application_id, "stage": "closed"}
    if app.stage != ApplicationStage.SIGNED:
        raise HTTPException(409, "The borrower must sign before staff can close the loan.")

    app.stage = ApplicationStage.CLOSED
    app.closing_date = datetime.now(UTC)
    await write_audit_event(
        session,
        event_type="stage_transition",
        user_id=user.user_id,
        user_role=user.role.value,
        application_id=application_id,
        event_data={"from_stage": "signed", "to_stage": "closed"},
    )
    await session.commit()
    return {"application_id": application_id, "stage": "closed"}
