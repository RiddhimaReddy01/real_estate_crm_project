# This project was developed with assistance from AI tools.
"""Borrower form and submission API contracts."""

from decimal import Decimal
from typing import Annotated

from db.enums import EmploymentStatus, LoanType
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

CurrencyAmount = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
PositiveAmount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
PropertyAddress = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class BorrowerIntakeFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    property_address: PropertyAddress | None = None
    property_value: PositiveAmount | None = None
    loan_amount: PositiveAmount | None = None
    loan_type: LoanType | None = None
    employment_status: EmploymentStatus | None = None
    gross_monthly_income: Annotated[Decimal, Field(ge=0, le=4_200_000, decimal_places=2)] | None = (
        None
    )
    monthly_debts: CurrencyAmount | None = None
    total_assets: CurrencyAmount | None = None
    credit_score: Annotated[int, Field(ge=300, le=850)] | None = None


class BorrowerIntakeResponse(BaseModel):
    application_id: int
    editable: bool
    borrower_name: str
    borrower_email: str
    fields: BorrowerIntakeFields
    missing_fields: list[str]
    assigned_officer_name: str | None = None


class BorrowerSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    officer_id: str = Field(min_length=1, max_length=255)
