# This project was developed with assistance from AI tools.
"""Borrower application intake and handoff to a selected loan officer."""

from decimal import Decimal
from uuid import uuid4

from db import Application, ApplicationBorrower, AuditEvent, get_db
from db.enums import ApplicationStage, LoanType, UserRole
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..agents.mind_integration import remember_borrower_handoff
from ..middleware.auth import CurrentUser, require_roles
from ..schemas.auth import UserContext
from ..schemas.borrower_workflow import (
    BorrowerIntakeFields,
    BorrowerIntakeResponse,
    BorrowerSubmitRequest,
)
from ..services.audit import write_audit_event
from ..services.completeness import check_completeness
from ..services.intake import REQUIRED_FIELDS, SUBMISSION_REQUIRED_FIELDS, update_application_fields
from ..services.products import PRODUCTS
from ..services.scope import apply_data_scope
from ..services.staff_directory import get_staff_member

router = APIRouter()

_DRAFT_STAGES = {ApplicationStage.INQUIRY, ApplicationStage.PREQUALIFICATION}

_MAX_LTV_BY_PRODUCT = {
    product.id: Decimal(str(product.eligibility.max_ltv_pct))
    for product in PRODUCTS
    if product.eligibility is not None
}


def _validate_ltv(
    loan_amount: Decimal | None, property_value: Decimal | None, loan_type: LoanType | None
) -> None:
    if loan_amount is None or not property_value or loan_type is None:
        return
    limit = _MAX_LTV_BY_PRODUCT[loan_type.value]
    ltv = loan_amount * 100 / property_value
    if ltv > limit:
        raise HTTPException(
            422,
            f"The loan amount is {ltv:.1f}% of the estimated property value. "
            f"This loan type allows up to {limit.normalize():f}%. "
            "Adjust the loan amount, property value, or loan type.",
        )


async def _load(
    session: AsyncSession, user: UserContext, application_id: int, *, lock: bool = False
) -> Application:
    stmt = (
        select(Application)
        .where(Application.id == application_id)
        .options(
            selectinload(Application.application_borrowers).joinedload(
                ApplicationBorrower.borrower
            ),
            selectinload(Application.financials),
        )
        .execution_options(populate_existing=True)
    )
    stmt = apply_data_scope(stmt, user.data_scope, user)
    if lock:
        stmt = stmt.with_for_update(of=Application)
    app = (await session.execute(stmt)).unique().scalar_one_or_none()
    if app is None:
        raise HTTPException(404, "Application not found.")
    return app


async def _snapshot(
    session: AsyncSession,
    app: Application,
    user: UserContext,
) -> BorrowerIntakeResponse:
    borrower = next(
        (link.borrower for link in app.application_borrowers if link.is_primary),
        None,
    )
    if borrower is None or (
        user.role == UserRole.BORROWER and borrower.keycloak_user_id != user.user_id
    ):
        raise HTTPException(403, "Only the primary borrower can manage the application form.")
    financials = next((row for row in app.financials if row.borrower_id == borrower.id), None)
    records = {"application": app, "borrower": borrower, "financials": financials}
    fields = {
        field: getattr(records[table], column, None)
        for field in BorrowerIntakeFields.model_fields
        for table, column, _ in (REQUIRED_FIELDS[field],)
    }
    officer_name = None
    if app.assigned_to:
        stmt = (
            select(AuditEvent.event_data["to_name"].as_string())
            .where(
                AuditEvent.application_id == app.id,
                AuditEvent.event_type == "application_handoff",
                AuditEvent.event_data["to_role"].as_string() == UserRole.LOAN_OFFICER.value,
                AuditEvent.event_data["to_user_id"].as_string() == app.assigned_to,
            )
            .order_by(AuditEvent.id.desc())
            .limit(1)
        )
        officer_name = await session.scalar(stmt)
    return BorrowerIntakeResponse(
        application_id=app.id,
        editable=user.role == UserRole.BORROWER
        and (
            app.stage in _DRAFT_STAGES
            or (app.stage == ApplicationStage.APPLICATION and not app.assigned_to)
        ),
        borrower_name=f"{borrower.first_name} {borrower.last_name}".strip(),
        borrower_email=borrower.email,
        fields=BorrowerIntakeFields.model_construct(**fields),
        missing_fields=[
            label
            for field, label in SUBMISSION_REQUIRED_FIELDS.items()
            if fields[field] is None
            or (isinstance(fields[field], str) and not fields[field].strip())
        ],
        assigned_officer_name=officer_name,
    )


@router.get(
    "/{application_id}/intake",
    response_model=BorrowerIntakeResponse,
    dependencies=[
        Depends(
            require_roles(
                UserRole.BORROWER, UserRole.LOAN_OFFICER, UserRole.UNDERWRITER, UserRole.ADMIN
            )
        )
    ],
)
async def get_intake(
    application_id: int,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> BorrowerIntakeResponse:
    return await _snapshot(session, await _load(session, user, application_id), user)


@router.patch(
    "/{application_id}/intake",
    response_model=BorrowerIntakeResponse,
    dependencies=[Depends(require_roles(UserRole.BORROWER))],
)
async def save_intake(
    application_id: int,
    body: BorrowerIntakeFields,
    user: CurrentUser,
    session: AsyncSession = Depends(get_db),
) -> BorrowerIntakeResponse:
    app = await _load(session, user, application_id, lock=True)
    current = await _snapshot(session, app, user)
    if not current.editable:
        raise HTTPException(409, "This application has been submitted for review.")
    fields = body.model_dump(mode="json", exclude_unset=True)
    if not fields:
        return current
    ltv_fields = {"loan_amount", "property_value", "loan_type"}
    if ltv_fields.intersection(fields):
        _validate_ltv(
            body.loan_amount if "loan_amount" in fields else current.fields.loan_amount,
            body.property_value if "property_value" in fields else current.fields.property_value,
            body.loan_type if "loan_type" in fields else current.fields.loan_type,
        )
    income = (
        body.gross_monthly_income
        if "gross_monthly_income" in fields
        else current.fields.gross_monthly_income
    )
    debts = body.monthly_debts if "monthly_debts" in fields else current.fields.monthly_debts
    if income and debts is not None and debts / income > Decimal("9.9999"):
        raise HTTPException(422, "Check the monthly income and debt amounts.")
    result = await update_application_fields(
        session,
        user,
        application_id,
        {key: str(value) if value is not None else None for key, value in fields.items()},
        allow_clear=True,
    )
    if result["errors"]:
        await session.rollback()
        raise HTTPException(422, "; ".join(result["errors"].values()))
    await session.commit()
    return await _snapshot(session, await _load(session, user, application_id), user)


@router.post(
    "/{application_id}/submit",
    response_model=BorrowerIntakeResponse,
    dependencies=[Depends(require_roles(UserRole.BORROWER))],
)
async def submit_application(
    application_id: int,
    body: BorrowerSubmitRequest,
    user: CurrentUser,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_db),
) -> BorrowerIntakeResponse:
    app = await _load(session, user, application_id, lock=True)
    current = await _snapshot(session, app, user)
    if app.stage not in _DRAFT_STAGES and app.assigned_to == body.officer_id:
        return current
    if not current.editable:
        raise HTTPException(409, "This application has already been submitted for review.")

    checklist = await check_completeness(session, user, application_id)
    if checklist is None:
        raise HTTPException(404, "Application not found.")
    missing = current.missing_fields + [
        item.label for item in checklist.requirements if not item.is_provided
    ]
    if missing:
        raise HTTPException(422, "Complete these items before submitting: " + ", ".join(missing))

    _validate_ltv(
        current.fields.loan_amount, current.fields.property_value, current.fields.loan_type
    )
    officer = await get_staff_member(UserRole.LOAN_OFFICER, body.officer_id)
    app.stage = ApplicationStage.APPLICATION
    app.assigned_to = officer.id
    mind_reference = str(uuid4())
    await write_audit_event(
        session,
        event_type="application_handoff",
        user_id=user.user_id,
        user_role=user.role.value,
        application_id=application_id,
        event_data={
            "action": "borrower_submission",
            "mind_reference": mind_reference,
            "from_role": user.role.value,
            "from_name": current.borrower_name,
            "to_role": UserRole.LOAN_OFFICER.value,
            "to_user_id": officer.id,
            "to_name": officer.name,
            "documents": [item.doc_type.value for item in checklist.requirements],
        },
    )
    await session.commit()
    background.add_task(remember_borrower_handoff, application_id, mind_reference)
    return await _snapshot(session, await _load(session, user, application_id), user)
