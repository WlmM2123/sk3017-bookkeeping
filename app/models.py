from datetime import date, datetime, timezone
from decimal import Decimal

from app.extensions import db

DEFAULT_CATEGORIES = [
    ("餐饮", "expense"),
    ("交通", "expense"),
    ("学习", "expense"),
    ("娱乐", "expense"),
    ("居住", "expense"),
    ("医疗", "expense"),
    ("其他支出", "expense"),
    ("工资", "income"),
    ("兼职", "income"),
    ("奖金", "income"),
    ("其他收入", "income"),
]


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Category(db.Model):
    __tablename__ = "categories"
    __table_args__ = (
        db.UniqueConstraint("name", "entry_type", name="uq_category_name_type"),
        db.CheckConstraint("entry_type IN ('income', 'expense')", name="ck_category_entry_type"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), nullable=False)
    entry_type = db.Column(db.String(10), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    entries = db.relationship("Entry", back_populates="category")


class Entry(db.Model):
    __tablename__ = "entries"
    __table_args__ = (
        db.CheckConstraint("amount >= 0", name="ck_entry_amount_nonnegative"),
        db.Index("ix_entries_occurred_on", "occurred_on"),
        db.Index("ix_entries_category_date", "category_id", "occurred_on"),
    )

    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    occurred_on = db.Column(db.Date, nullable=False, default=date.today)
    note = db.Column(db.String(200), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    category = db.relationship("Category", back_populates="entries")

    @property
    def entry_type(self):
        return self.category.entry_type


class MonthlyBudget(db.Model):
    __tablename__ = "monthly_budgets"
    __table_args__ = (
        db.CheckConstraint("amount > 0", name="ck_budget_amount_positive"),
    )

    id = db.Column(db.Integer, primary_key=True)
    month = db.Column(db.String(7), nullable=False, unique=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )
