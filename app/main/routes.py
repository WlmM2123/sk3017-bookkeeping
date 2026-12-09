from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import current_app, flash, redirect, render_template, request, url_for
from sqlalchemy import extract, func, select

from app.extensions import db
from app.main import main_bp
from app.models import Category, Entry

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

    entries_query = (
        select(Entry)
        .join(Entry.category)
        .where(Entry.occurred_on >= start_date, Entry.occurred_on < end_date)
    )
    entries_query = apply_entry_filters(entries_query, filters)
    count_query = select(func.count()).select_from(entries_query.subquery())
    total_entries = db.session.scalar(count_query) or 0
    page_size = current_app.config["PAGE_SIZE"]
    page_count = max(1, (total_entries + page_size - 1) // page_size)
    page = _positive_int(request.args.get("page"), 1)
    page = min(page, page_count)
    entries = db.session.scalars(
        entries_query.order_by(Entry.occurred_on.desc(), Entry.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()

    totals_query = (
        select(Category.entry_type, func.coalesce(func.sum(Entry.amount), 0))
        .select_from(Entry)
        .join(Entry.category)
        .where(Entry.occurred_on >= start_date, Entry.occurred_on < end_date)
    )
    totals_query = apply_category_filters(totals_query, filters)
    totals = dict(db.session.execute(totals_query.group_by(Category.entry_type)).all())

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
        entries=entries,
        filters=filters,
        page=page,
        page_count=page_count,
        total_entries=total_entries,
        month_income=Decimal(totals.get("income", 0)),
        month_expense=Decimal(totals.get("expense", 0)),
        month_balance=Decimal(totals.get("income", 0)) - Decimal(totals.get("expense", 0)),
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
    return redirect_to_dashboard()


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
    return redirect_to_dashboard()


def entry_form(entry=None):
    categories = db.session.scalars(
        select(Category).order_by(Category.entry_type, Category.name)
    ).all()
    values = {
        "amount": "" if entry is None else f"{entry.amount:.2f}",
        "entry_type": "expense" if entry is None else entry.category.entry_type,
        "category_id": "" if entry is None else str(entry.category_id),
        "occurred_on": date.today().isoformat() if entry is None else entry.occurred_on.isoformat(),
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
            return redirect_to_dashboard()

    return render_template(
        "entry_form.html",
        entry=entry,
        values=values,
        categories=categories,
        filters=read_filters(),
        entry_type_labels=ENTRY_TYPE_LABELS,
    )


def read_filters():
    month_value = request.values.get("month", date.today().strftime("%Y-%m"))
    try:
        selected_month = datetime.strptime(month_value, "%Y-%m").date().replace(day=1)
        if selected_month.strftime("%Y-%m") != month_value:
            raise ValueError
    except ValueError:
        selected_month = date.today().replace(day=1)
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


def apply_entry_filters(query, filters):
    query = apply_category_filters(query, filters)
    if filters["entry_type"]:
        query = query.where(Category.entry_type == filters["entry_type"])
    return query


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


def redirect_to_dashboard():
    filters = read_filters()
    return redirect(
        url_for(
            "main.dashboard",
            month=filters["month"],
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
