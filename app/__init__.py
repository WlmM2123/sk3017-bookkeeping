import os
import secrets
from datetime import date, datetime
from decimal import Decimal

from dotenv import load_dotenv
from flask import Flask, flash, redirect, url_for
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import func, select

from app.extensions import db

csrf = CSRFProtect()


def create_app(test_config=None):
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY") or secrets.token_urlsafe(32),
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "DATABASE_URL",
            "sqlite:///bookkeeping.db",
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        PAGE_SIZE=10,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    csrf.init_app(app)

    from app.main import main_bp

    app.register_blueprint(main_bp)
    register_template_helpers(app)
    register_cli_commands(app)

    @app.context_processor
    def provide_common_template_data():
        return {"today_label": datetime.now().strftime("%Y年%m月%d日")}

    return app


def register_template_helpers(app):
    @app.template_filter("money")
    def money(value):
        return f"¥{Decimal(value):,.2f}"


def register_cli_commands(app):
    @app.cli.command("init-db")
    def init_db():
        """Create the configured database tables and built-in categories."""
        from app.models import Category, DEFAULT_CATEGORIES, Entry

        db.create_all()
        for index in Entry.__table__.indexes:
            index.create(bind=db.engine, checkfirst=True)
        for name, entry_type in DEFAULT_CATEGORIES:
            existing = db.session.scalar(
                select(Category).where(
                    Category.name == name,
                    Category.entry_type == entry_type,
                )
            )
            if existing is None:
                db.session.add(Category(name=name, entry_type=entry_type))
        db.session.commit()
        print("Database tables and built-in categories are ready.")

    @app.cli.command("seed-demo")
    def seed_demo():
        """Add 60 example records across the current and two prior months."""
        from app.models import Category, DEFAULT_CATEGORIES
        from app.seed import seed_demo_budget, seed_demo_data

        db.create_all()
        if db.session.scalar(select(func.count()).select_from(Category)) == 0:
            default_categories = [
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
            db.session.add_all(
                Category(name=name, entry_type=entry_type)
                for name, entry_type in DEFAULT_CATEGORIES
            )
            db.session.commit()
        created_count = seed_demo_data(db.session, date.today())
        budget_created = seed_demo_budget(db.session, date.today())
        if created_count == 0:
            print("Demo records already exist. No records were added.")
        else:
            print(f"Added {created_count} demo records.")
        if budget_created:
            print("Added a 15,000.00 demo budget for the current month.")
