from calendar import monthrange
from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.models import Category, Entry, MonthlyBudget


EXPENSE_NAMES = ["餐饮", "交通", "学习", "娱乐", "居住", "医疗", "其他支出"]
INCOME_NAMES = ["工资", "兼职", "奖金", "其他收入"]


def seed_demo_data(session, today):
    marker = "[演示数据]"
    existing_demo = session.scalar(
        select(Entry.id).where(Entry.note.startswith(marker)).limit(1)
    )
    if existing_demo is not None:
        return 0

    categories = {
        (category.name, category.entry_type): category
        for category in session.scalars(select(Category)).all()
    }
    expense_categories = [
        categories[(name, "expense")]
        for name in EXPENSE_NAMES
        if (name, "expense") in categories
    ]
    income_categories = [
        categories[(name, "income")]
        for name in INCOME_NAMES
        if (name, "income") in categories
    ]
    if not expense_categories or not income_categories:
        raise RuntimeError("Initialize the database before seeding demo data.")

    entries = []
    for index in range(60):
        month_offset = index % 3
        year, month = _subtract_months(today.year, today.month, month_offset)
        day = min(((index * 7) % 27) + 1, monthrange(year, month)[1])
        is_income = index % 4 == 0
        category_list = income_categories if is_income else expense_categories
        category = category_list[(index * 3) % len(category_list)]
        amount = Decimal(120 + (index * 47) % 1480).quantize(Decimal("0.01"))
        entries.append(
            Entry(
                amount=amount,
                category=category,
                occurred_on=date(year, month, day),
                note=f"{marker} 第 {index + 1} 条",
            )
        )
    session.add_all(entries)
    session.commit()
    return len(entries)


def seed_demo_budget(session, today):
    month = today.strftime("%Y-%m")
    budget = session.scalar(
        select(MonthlyBudget).where(MonthlyBudget.month == month)
    )
    if budget is None:
        session.add(MonthlyBudget(month=month, amount=Decimal("15000.00")))
        session.commit()
        return True
    return False


def _subtract_months(year, month, offset):
    month_index = year * 12 + month - 1 - offset
    return month_index // 12, month_index % 12 + 1
