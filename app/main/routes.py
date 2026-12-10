from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import current_app, flash, redirect, render_template, request, url_for
from sqlalchemy import extract, func, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.extensions import db
from app.main import main_bp
from app.models import Category, Entry, MonthlyBudget

ENTRY_TYPES = {"expense", "income"}
ENTRY_TYPE_LABELS = {"expense": "支出", "income": "收入"}


@main_bp.get("/")
def dashboard():
    filters = read_filters()
    start_date = date(filters["year"], filters["month_number"], 1)
    end_date = _next_month(start_date)
    categories = db.session.scalars(
        select(Category).order_by(Category.entry_type, Category.name)
    ).all()

    totals_query = (
        select(Category.entry_type, func.sum(Entry.amount), func.count(Entry.id))
        .select_from(Entry)
        .join(Entry.category)
        .where(Entry.occurred_on >= start_date, Entry.occurred_on < end_date)
    )
    totals_query = apply_category_filters(totals_query, filters)
    rows = db.session.execute(totals_query.group_by(Category.entry_type)).all()
    totals = {kind: amount for kind, amount, _ in rows}
    budget_status = get_budget_status(start_date, end_date)

    pie_query = (
        select(Category.name, func.sum(Entry.amount))
        .select_from(Entry)
        .join(Entry.category)
        .where(
            Entry.occurred_on >= start_date,
            Entry.occurred_on < end_date,
            Category.entry_type == "expense",
        )
    )
    if filters["category_id"] is not None:
        pie_query = pie_query.where(Category.id == filters["category_id"])
    if filters["entry_type"] not in (None, "expense"):
        pie_query = pie_query.where(False)
    pie_rows = db.session.execute(
        pie_query.group_by(Category.id, Category.name).order_by(Category.id)
    ).all()
    pie_data = [{"name": name, "value": float(value)} for name, value in pie_rows]

    month_labels, income_values, expense_values, has_monthly_data = monthly_chart_data(start_date, filters)
    daily_labels, daily_values, has_daily_data = daily_chart_data(start_date, filters)

    return render_template(
        "dashboard.html",
        categories=categories,
        filters=filters,
        section="dashboard",
        filter_endpoint="main.dashboard",
        total_entries=sum(count for _, _, count in rows),
        month_income=Decimal(totals.get("income", 0)),
        month_expense=Decimal(totals.get("expense", 0)),
        month_balance=Decimal(totals.get("income", 0)) - Decimal(totals.get("expense", 0)),
        **budget_status,
        pie_data=pie_data,
        month_labels=month_labels,
        has_monthly_data=has_monthly_data,
        income_values=income_values,
        expense_values=expense_values,
        daily_labels=daily_labels,
        daily_values=daily_values,
        has_daily_data=has_daily_data,
        entry_type_labels=ENTRY_TYPE_LABELS,
    )


@main_bp.get("/entries")
def entries():
    filters = read_filters()
    start = date(filters["year"], filters["month_number"], 1)
    query = apply_category_filters(
        select(Entry)
        .join(Entry.category)
        .where(Entry.occurred_on >= start, Entry.occurred_on < _next_month(start)),
        filters,
    )
    total = db.session.scalar(select(func.count()).select_from(query.subquery())) or 0
    page_size = current_app.config["PAGE_SIZE"]
    page_count = max(1, (total + page_size - 1) // page_size)
    page = min(_positive_int(request.args.get("page"), 1), page_count)
    rows = db.session.scalars(
        query.order_by(Entry.occurred_on.desc(), Entry.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    categories = db.session.scalars(select(Category).order_by(Category.entry_type, Category.name)).all()
    return render_template(
        "entries.html", section="entries", filters=filters, filter_endpoint="main.entries",
        entries=rows, categories=categories, page=page, page_count=page_count,
        total_entries=total, entry_type_labels=ENTRY_TYPE_LABELS,
    )


@main_bp.get("/categories")
def categories():
    rows = db.session.execute(
        select(Category, func.count(Entry.id))
        .outerjoin(Category.entries)
        .group_by(Category.id)
        .order_by(Category.entry_type, Category.name)
    ).all()
    return render_template(
        "categories.html", section="categories", categories=rows,
        entry_type_labels=ENTRY_TYPE_LABELS,
    )


@main_bp.get("/budgets")
def budgets():
    filters = read_filters()
    start = date(filters["year"], filters["month_number"], 1)
    return render_template(
        "budgets.html", section="budgets", filters=filters,
        **get_budget_status(start, _next_month(start)),
    )


def get_budget_status(start, end):
    budget = db.session.scalar(
        select(MonthlyBudget).where(MonthlyBudget.month == start.strftime("%Y-%m"))
    )
    spent = Decimal(db.session.scalar(
        select(func.coalesce(func.sum(Entry.amount), 0))
        .join(Entry.category)
        .where(
            Entry.occurred_on >= start,
            Entry.occurred_on < end,
            Category.entry_type == "expense",
        )
    ))
    return {
        "monthly_budget": budget,
        "budget_spent": spent,
        "budget_percent": spent * 100 / budget.amount if budget else None,
        "budget_warning": budget is not None and spent > budget.amount * Decimal("0.80"),
    }


@main_bp.route("/entries/new", methods=["GET", "POST"])
def create_entry():
    return entry_form()


@main_bp.route("/entries/<int:entry_id>/edit", methods=["GET", "POST"])
def edit_entry(entry_id):
    entry = db.get_or_404(Entry, entry_id)
    return entry_form(entry)


@main_bp.post("/entries/<int:entry_id>/delete")
def delete_entry(entry_id):
    entry = db.get_or_404(Entry, entry_id)
    db.session.delete(entry)
    db.session.commit()
    flash("这条记录已删除。", "success")
    return redirect_to_filtered_page("main.entries")


@main_bp.post("/categories")
def create_category():
    name = request.form.get("name", "").strip()
    entry_type = request.form.get("entry_type", "")
    if not name or len(name) > 40:
        flash("分类名称需为 1–40 个字符。", "error")
    elif entry_type not in ENTRY_TYPES:
        flash("请选择有效的分类类型。", "error")
    else:
        existing = db.session.scalar(
            select(Category).where(
                Category.name == name,
                Category.entry_type == entry_type,
            )
        )
        if existing:
            flash("这个分类已经存在。", "error")
        else:
            db.session.add(Category(name=name, entry_type=entry_type))
            db.session.commit()
            flash(f"已添加“{name}”分类。", "success")
    return redirect(url_for("main.categories"))


@main_bp.post("/budgets")
def save_budget():
    month = request.form.get("month", "")
    if parse_month(month) is None:
        flash("请先选择有效的预算月份。", "error")
        return redirect(url_for("main.budgets"))
    amount = parse_amount(request.form.get("amount", "").strip())
    if amount is None or amount <= 0:
        flash("月预算必须是大于 0 且最多保留两位小数的金额。", "error")
        return redirect(url_for("main.budgets", month=month))

    values = {"month": month, "amount": amount}
    if db.engine.dialect.name == "mysql":
        statement = mysql_insert(MonthlyBudget).values(**values)
        statement = statement.on_duplicate_key_update(
            amount=amount, updated_at=func.current_timestamp()
        )
    else:
        statement = sqlite_insert(MonthlyBudget).values(**values)
        statement = statement.on_conflict_do_update(
            index_elements=[MonthlyBudget.month],
            set_={"amount": amount, "updated_at": func.current_timestamp()},
        )
    db.session.execute(statement)
    db.session.commit()
    flash(f"{month} 的月预算已保存。", "success")
    return redirect(url_for("main.budgets", month=month))


@main_bp.post("/budgets/<int:budget_id>/delete")
def delete_budget(budget_id):
    budget = db.get_or_404(MonthlyBudget, budget_id)
    db.session.delete(budget)
    db.session.commit()
    flash(f"{budget.month} 的月预算已清除。", "success")
    return redirect(url_for("main.budgets", month=budget.month))


def entry_form(entry=None):
    categories = db.session.scalars(
        select(Category).order_by(Category.entry_type, Category.name)
    ).all()
    filters = read_filters()
    values = {
        "amount": "" if entry is None else f"{entry.amount:.2f}",
        "entry_type": "expense" if entry is None else entry.category.entry_type,
        "category_id": "" if entry is None else str(entry.category_id),
        "occurred_on": default_entry_date(filters) if entry is None else entry.occurred_on.isoformat(),
        "note": "" if entry is None else entry.note,
    }
    if request.method == "POST":
        values = {key: request.form.get(key, "").strip() for key in values}
        amount = parse_amount(values["amount"])
        occurred_on = parse_date(values["occurred_on"])
        entry_type = values["entry_type"]
        category_id = _positive_int(values["category_id"], 0)
        category = db.session.get(Category, category_id)
        errors = []
        if amount is None:
            errors.append("金额必须是非负数，最多保留两位小数。")
        if occurred_on is None:
            errors.append("请输入有效日期。")
        if entry_type not in ENTRY_TYPES:
            errors.append("请选择收入或支出。")
        if category is None or category.entry_type != entry_type:
            errors.append("请选择与收支类型匹配的分类。")
        if len(values["note"]) > 200:
            errors.append("备注不能超过 200 个字符。")
        if errors:
            for error in errors:
                flash(error, "error")
        else:
            if entry is None:
                entry = Entry()
            entry.amount = amount
            entry.category = category
            entry.occurred_on = occurred_on
            entry.note = values["note"]
            db.session.add(entry)
            db.session.commit()
            flash("记录已保存。", "success")
            return redirect_to_filtered_page("main.entries", default_month=occurred_on.strftime("%Y-%m"))

    return render_template(
        "entry_form.html",
        section="entries",
        entry=entry,
        values=values,
        categories=categories,
        filters=filters,
        entry_type_labels=ENTRY_TYPE_LABELS,
    )


def read_filters():
    current_month = date.today().replace(day=1)
    month_value = request.values.get("month", current_month.strftime("%Y-%m"))
    selected_month = parse_month(month_value)
    if selected_month is None:
        selected_month = current_month
        flash("月份格式无效，已切换到本月。", "error")

    entry_type = request.values.get("type") or None
    if entry_type not in ENTRY_TYPES:
        if entry_type is not None:
            flash("收支类型无效，已清除该筛选。", "error")
        entry_type = None

    category_id = _positive_int(request.values.get("category"), 0) or None
    if category_id is not None and db.session.get(Category, category_id) is None:
        category_id = None
        flash("分类筛选无效，已清除该筛选。", "error")

    return {
        "month": selected_month.strftime("%Y-%m"),
        "year": selected_month.year,
        "month_number": selected_month.month,
        "category_id": category_id,
        "entry_type": entry_type,
    }


def parse_month(value):
    try:
        month = datetime.strptime(value, "%Y-%m").date()
    except ValueError:
        return None
    if date(1000, 6, 1) <= month <= date(9999, 11, 1):
        if month.strftime("%Y-%m") == value:
            return month
    return None


def apply_category_filters(query, filters):
    if filters["category_id"] is not None:
        query = query.where(Category.id == filters["category_id"])
    if filters["entry_type"]:
        query = query.where(Category.entry_type == filters["entry_type"])
    return query


def monthly_chart_data(selected_month, filters):
    first_month = _subtract_months(selected_month, 5)
    next_month = _next_month(selected_month)
    year_expr = extract("year", Entry.occurred_on)
    month_expr = extract("month", Entry.occurred_on)
    query = (
        select(
            year_expr.label("year"),
            month_expr.label("month"),
            Category.entry_type,
            func.sum(Entry.amount),
        )
        .select_from(Entry)
        .join(Entry.category)
        .where(Entry.occurred_on >= first_month, Entry.occurred_on < next_month)
    )
    query = apply_category_filters(query, filters)
    rows = db.session.execute(
        query.group_by(year_expr, month_expr, Category.entry_type)
    ).all()
    monthly_totals = {
        (int(year), int(month), entry_type): Decimal(amount)
        for year, month, entry_type, amount in rows
    }

    labels, income_values, expense_values = [], [], []
    month_start = first_month
    for _ in range(6):
        key = (month_start.year, month_start.month)
        labels.append(month_start.strftime("%Y-%m"))
        income_values.append(float(monthly_totals.get((*key, "income"), 0)))
        expense_values.append(float(monthly_totals.get((*key, "expense"), 0)))
        month_start = _next_month(month_start)
    return labels, income_values, expense_values, bool(monthly_totals)


def daily_chart_data(selected_month, filters):
    first_day = selected_month
    next_month = _next_month(first_day)
    query = (
        select(Entry.occurred_on, func.sum(Entry.amount))
        .select_from(Entry)
        .join(Entry.category)
        .where(
            Entry.occurred_on >= first_day,
            Entry.occurred_on < next_month,
            Category.entry_type == "expense",
        )
    )
    if filters["category_id"] is not None:
        query = query.where(Category.id == filters["category_id"])
    if filters["entry_type"] not in (None, "expense"):
        query = query.where(False)
    daily_totals = {
        day: Decimal(amount)
        for day, amount in db.session.execute(
            query.group_by(Entry.occurred_on).order_by(Entry.occurred_on)
        ).all()
    }
    day_count = monthrange(first_day.year, first_day.month)[1]
    labels = [f"{day:02d}" for day in range(1, day_count + 1)]
    values = [
        float(daily_totals.get(date(first_day.year, first_day.month, day), 0))
        for day in range(1, day_count + 1)
    ]
    return labels, values, bool(daily_totals)


def parse_amount(raw_value):
    try:
        amount = Decimal(raw_value)
    except (InvalidOperation, TypeError, ValueError):
        return None
    if not amount.is_finite() or amount < 0 or amount.as_tuple().exponent < -2:
        return None
    if amount > Decimal("9999999999.99"):
        return None
    return amount.quantize(Decimal("0.01"))


def parse_date(raw_value):
    try:
        return date.fromisoformat(raw_value)
    except (TypeError, ValueError):
        return None


def default_entry_date(filters):
    today = date.today()
    if filters["month"] == today.strftime("%Y-%m"):
        return today.isoformat()
    return f"{filters['month']}-01"


def redirect_to_filtered_page(endpoint, default_month=None):
    filters = read_filters()
    return redirect(
        url_for(
            endpoint,
            month=default_month if default_month and not request.values.get("month") else filters["month"],
            category=filters["category_id"],
            type=filters["entry_type"],
        )
    )


def _positive_int(raw_value, default):
    try:
        value = int(raw_value)
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def _next_month(month_start):
    if month_start.month == 12:
        return date(month_start.year + 1, 1, 1)
    return date(month_start.year, month_start.month + 1, 1)


def _subtract_months(month_start, months):
    month_index = month_start.year * 12 + month_start.month - 1 - months
    year = month_index // 12
    month = month_index % 12 + 1
    return date(year, month, 1)
