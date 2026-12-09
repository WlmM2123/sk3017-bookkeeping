from datetime import date

import pytest

from app import create_app
from app.extensions import db
from app.models import Category


@pytest.fixture
def app(tmp_path):
    database_file = tmp_path / "test-bookkeeping.sqlite"
    application = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_file.as_posix()}",
            "SECRET_KEY": "pytest-secret",
        }
    )
    with application.app_context():
        db.create_all()
        db.session.add_all(
            [
                Category(name="餐饮", entry_type="expense"),
                Category(name="工资", entry_type="income"),
                Category(name="书籍", entry_type="expense"),
            ]
        )
        db.session.commit()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def current_month():
    return date.today().replace(day=1).strftime("%Y-%m")
