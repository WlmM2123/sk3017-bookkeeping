from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import Entry, MonthlyBudget

MONTH = "2026-12"


@pytest.mark.parametrize("expense,warning", [
    ("79.99", False), ("80.00", False), ("80.01", True), ("100.01", True),
])
def test_budget_uses_unfiltered_monthly_expenses(client, app, expense, warning):
    db.session.add_all([
        Entry(amount=Decimal(expense), category_id=1, occurred_on=date(2026, 12, 1)),
        Entry(amount=Decimal("99"), category_id=2, occurred_on=date(2026, 12, 31)),
        Entry(amount=Decimal("99"), category_id=1, occurred_on=date(2027, 1, 1)),
    ])
    db.session.commit()
    response = client.post(
        "/budgets?type=income&category=2",
        data={"month": MONTH, "amount": "100.00"},
        follow_redirects=True,
    )
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert f"已支出 ¥{expense}" in body
    assert ('class="budget-warning"' in body) is warning
    assert ("已超出本月预算" in body) is (expense == "100.01")


def test_budget_edit_is_month_specific_and_can_be_cleared(client, app):
    for month, amount in [(MONTH, "100"), (MONTH, "200"), ("2027-01", "300")]:
        assert client.post("/budgets", data={"month": month, "amount": amount}).status_code == 302

    budgets = db.session.scalars(select(MonthlyBudget).order_by(MonthlyBudget.month)).all()
    assert [(budget.month, budget.amount) for budget in budgets] == [
        (MONTH, Decimal("200.00")), ("2027-01", Decimal("300.00")),
    ]
    body = client.get("/?month=2027-01").get_data(as_text=True)
    assert "全月已支出 <strong>¥0.00</strong>" in body
    assert 'class="budget-warning"' not in body
    response = client.post(f"/budgets/{budgets[0].id}/delete?month={MONTH}", follow_redirects=True)
    assert response.status_code == 200
    assert 'aria-label="月度预算用量"' not in response.get_data(as_text=True)
    assert db.session.scalar(select(MonthlyBudget.month)) == "2027-01"


@pytest.mark.parametrize("month,amount", [
    (MONTH, "0"), (MONTH, "-100"), (MONTH, "1.234"), ("2026-13", "100"),
])
def test_invalid_budget_input_does_not_write(client, app, month, amount):
    response = client.post("/budgets", data={"month": month, "amount": amount}, follow_redirects=True)
    assert response.status_code == 200
    assert 'class="flash flash-error"' in response.get_data(as_text=True)
    assert db.session.scalar(select(MonthlyBudget)) is None
