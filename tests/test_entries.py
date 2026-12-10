from datetime import date
from decimal import Decimal

from sqlalchemy import func, select

from app.extensions import db
from app.models import Category, Entry


def test_create_entry_stores_decimal_amount_and_shows_confirmation(client, app):
    response = client.post(
        "/entries/new",
        data={
            "amount": "12.30",
            "entry_type": "expense",
            "category_id": "1",
            "occurred_on": date.today().isoformat(),
            "note": "午餐",
        },
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "记录已保存" in response.get_data(as_text=True)
    with app.app_context():
        entry = db.session.scalar(select(Entry))
        assert entry.amount == Decimal("12.30")
        assert entry.note == "午餐"


def test_invalid_amount_is_rejected(client, app):
    response = client.post(
        "/entries/new",
        data={
            "amount": "1.234",
            "entry_type": "expense",
            "category_id": "1",
            "occurred_on": date.today().isoformat(),
            "note": "invalid cents",
        },
    )

    assert response.status_code == 200
    assert "最多保留两位小数" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalar(select(Entry.id)) is None


def test_category_must_match_entry_type(client, app):
    response = client.post(
        "/entries/new",
        data={
            "amount": "50.00",
            "entry_type": "income",
            "category_id": "1",
            "occurred_on": date.today().isoformat(),
            "note": "mismatched category",
        },
    )

    assert response.status_code == 200
    assert "请选择与收支类型匹配的分类" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalar(select(Entry.id)) is None


def test_dashboard_handles_empty_month_and_combined_filters(client):
    response = client.get("/?month=2024-02&type=expense&category=3")
    content = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "2024-02" in content
    assert "chart-data" in content
    assert 'value="expense" selected' in content
    assert 'value="3" selected' in content
    records = client.get("/entries?month=2024-02&type=expense&category=3")
    assert "暂无符合条件的账目" in records.get_data(as_text=True)
    assert "chart-data" not in records.get_data(as_text=True)


def test_edit_entry_preserves_selected_month(client, app):
    with app.app_context():
        entry = Entry(
            amount=Decimal("18.00"),
            category_id=1,
            occurred_on=date(2024, 2, 10),
            note="原备注",
        )
        db.session.add(entry)
        db.session.commit()
        entry_id = entry.id

    response = client.post(
        f"/entries/{entry_id}/edit?month=2024-02",
        data={
            "month": "2024-02",
            "amount": "21.50",
            "entry_type": "expense",
            "category_id": "1",
            "occurred_on": "2024-02-12",
            "note": "修改后的备注",
        },
    )

    assert response.status_code == 302
    assert "month=2024-02" in response.headers["Location"]
    with app.app_context():
        entry = db.session.get(Entry, entry_id)
        assert entry.amount == Decimal("21.50")
        assert entry.occurred_on == date(2024, 2, 12)
        assert entry.note == "修改后的备注"


def test_delete_entry_removes_record(client, app):
    with app.app_context():
        entry = Entry(
            amount=Decimal("8.00"),
            category_id=1,
            occurred_on=date(2024, 2, 10),
            note="待删除",
        )
        db.session.add(entry)
        db.session.commit()
        entry_id = entry.id

    response = client.post(f"/entries/{entry_id}/delete?month=2024-02")

    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(Entry, entry_id) is None


def test_add_custom_category(client, app):
    response = client.post(
        "/categories",
        data={"name": "宠物用品", "entry_type": "expense"},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "已添加“宠物用品”分类" in response.get_data(as_text=True)
    assert "宠物用品" in response.get_data(as_text=True)


def test_duplicate_custom_category_is_not_inserted(client, app):
    client.post("/categories", data={"name": "宠物用品", "entry_type": "expense"})
    response = client.post(
        "/categories",
        data={"name": "宠物用品", "entry_type": "expense"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "这个分类已经存在" in response.get_data(as_text=True)
    assert db.session.scalar(
        select(func.count()).select_from(Category).where(
            Category.name == "宠物用品",
            Category.entry_type == "expense",
        )
    ) == 1


def test_invalid_date_is_rejected(client, app):
    response = client.post(
        "/entries/new",
        data={
            "amount": "12.00",
            "entry_type": "expense",
            "category_id": "1",
            "occurred_on": "2026-02-30",
            "note": "invalid date",
        },
    )

    assert response.status_code == 200
    assert "请输入有效日期" in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalar(select(Entry.id)) is None


def test_expenses_are_separated_into_dashboard_entries_categories_and_budgets(client):
    dashboard = client.get("/?month=2024-02")
    entries = client.get("/entries?month=2024-02")
    categories = client.get("/categories")
    budgets = client.get("/budgets?month=2024-02")

    assert dashboard.status_code == 200
    assert "chart-data" in dashboard.get_data(as_text=True)
    assert entries.status_code == 200
    assert "账目明细" in entries.get_data(as_text=True)
    assert "chart-data" not in entries.get_data(as_text=True)
    assert categories.status_code == 200
    assert "支出分类" in categories.get_data(as_text=True)
    assert "收入分类" in categories.get_data(as_text=True)
    assert budgets.status_code == 200
    assert "月度预算" in budgets.get_data(as_text=True)
    assert "保存预算" in budgets.get_data(as_text=True)


def test_new_entry_reached_from_a_past_month_defaults_to_that_month(client):
    response = client.get("/entries/new?month=2024-02")
    assert response.status_code == 200
    assert 'value="2024-02-01"' in response.get_data(as_text=True)

