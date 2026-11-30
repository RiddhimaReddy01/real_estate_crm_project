# This project was developed with assistance from AI tools.
"""Outbound email notifications for borrower-facing lifecycle events.

When SMTP_HOST is unset (the default), all functions are no-ops and the
application runs in audit-only mode -- identical to MVP behaviour.

Email tasks are fire-and-forget: callers use asyncio.create_task() so a
transient SMTP failure never blocks the main request path.
"""

import asyncio
import logging
import smtplib
from email.message import EmailMessage

from db import ApplicationBorrower, Borrower
from db.database import SessionLocal
from sqlalchemy import select

from ..core.config import settings

logger = logging.getLogger(__name__)


async def _get_primary_borrower_email(application_id: int) -> str | None:
    async with SessionLocal() as session:
        stmt = (
            select(Borrower.email)
            .join(ApplicationBorrower, ApplicationBorrower.borrower_id == Borrower.id)
            .where(
                ApplicationBorrower.application_id == application_id,
                ApplicationBorrower.is_primary.is_(True),
            )
        )
        return (await session.execute(stmt)).scalar_one_or_none()


def _send_sync(to: str, subject: str, body: str) -> None:
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM_ADDRESS
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as smtp:  # type: ignore[arg-type]
        if settings.SMTP_USE_TLS:
            smtp.starttls()
        if settings.SMTP_USERNAME:
            smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD or "")
        smtp.send_message(msg)


async def _send(to: str, subject: str, body: str) -> None:
    if not settings.SMTP_HOST:
        return
    try:
        await asyncio.to_thread(_send_sync, to, subject, body)
    except Exception:
        logger.exception("Failed to send email to %s (subject: %s)", to, subject)


async def notify_condition_issued(
    application_id: int,
    description: str,
    severity: str,
    due_date: str | None = None,
) -> None:
    email = await _get_primary_borrower_email(application_id)
    if not email:
        return
    due_line = f"\nRequired by: {due_date[:10]}" if due_date else ""
    await _send(
        to=email,
        subject=f"Action required on your loan application #{application_id}",
        body=(
            f"A new condition has been placed on your loan application #{application_id}.\n\n"
            f"Condition: {description}\n"
            f"Severity: {severity}{due_line}\n\n"
            "Please log in to your borrower portal to respond or upload supporting documents.\n\n"
            "This is a simulated notification for demonstration purposes."
        ),
    )


async def notify_prequalification_issued(
    application_id: int,
    product_name: str,
    max_amount: float,
    rate_pct: float,
    expires_date: str,
) -> None:
    email = await _get_primary_borrower_email(application_id)
    if not email:
        return
    await _send(
        to=email,
        subject=f"Congratulations — you've been pre-qualified (application #{application_id})",
        body=(
            f"Great news! You have been pre-qualified for application #{application_id}.\n\n"
            f"Product: {product_name}\n"
            f"Maximum loan amount: ${max_amount:,.2f}\n"
            f"Estimated rate: {rate_pct:.2f}%\n"
            f"Valid until: {expires_date}\n\n"
            "Log in to your borrower portal to continue your application.\n\n"
            "This is a simulated notification for demonstration purposes."
        ),
    )


async def notify_decision_rendered(
    application_id: int,
    decision_type: str,
    denial_reasons: list[str] | None = None,
) -> None:
    email = await _get_primary_borrower_email(application_id)
    if not email:
        return

    if decision_type in ("approved", "conditional_approval"):
        subject = f"Your loan application #{application_id} has been approved"
        body = (
            f"Your loan application #{application_id} has been {'approved' if decision_type == 'approved' else 'conditionally approved'}.\n\n"
            "Please log in to your borrower portal for next steps.\n\n"
            "This is a simulated notification for demonstration purposes."
        )
    elif decision_type == "denied":
        reasons_text = (
            "\n".join(f"  - {r}" for r in denial_reasons)
            if denial_reasons
            else "  - See portal for details"
        )
        subject = f"Decision on your loan application #{application_id}"
        body = (
            f"We have completed our review of loan application #{application_id}.\n\n"
            f"Decision: Denied\n\nReasons:\n{reasons_text}\n\n"
            "You have the right to request a written statement of the reasons within 60 days.\n"
            "Log in to your portal for the full adverse action notice.\n\n"
            "This is a simulated notification for demonstration purposes."
        )
    else:
        subject = f"Update on your loan application #{application_id}"
        body = (
            f"There is an update on your loan application #{application_id} (status: {decision_type}).\n\n"
            "Please log in to your borrower portal for details.\n\n"
            "This is a simulated notification for demonstration purposes."
        )

    await _send(to=email, subject=subject, body=body)
