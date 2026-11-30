# This project was developed with assistance from AI tools.

from decimal import Decimal

import pytest
from db.enums import LoanType
from fastapi import HTTPException

from src.routes.borrower_workflow import _validate_ltv


@pytest.mark.parametrize(
    ("loan_amount", "loan_type"),
    [
        ("291000", LoanType.CONVENTIONAL_30),
        ("300000", LoanType.VA),
        ("300000", None),
    ],
)
def test_intake_ltv_allows_product_limit_or_incomplete_draft(loan_amount, loan_type):
    _validate_ltv(Decimal(loan_amount), Decimal("300000"), loan_type)


def test_intake_ltv_requires_correction_of_oversized_loan():
    with pytest.raises(HTTPException) as error:
        _validate_ltv(Decimal("500000"), Decimal("300000"), LoanType.CONVENTIONAL_30)

    assert error.value.status_code == 422
    assert "166.7%" in error.value.detail
    assert "97%" in error.value.detail
