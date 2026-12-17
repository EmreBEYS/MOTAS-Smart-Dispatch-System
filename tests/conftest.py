import os
import sys

# app.py import edilmeden önce zorunlu ortam değişkenleri ayarlanmalı
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ["SESSION_COOKIE_SECURE"] = "false"
os.environ["RATELIMIT_ENABLED"] = "true"
os.environ.pop("OPENAI_API_KEY", None)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from werkzeug.security import generate_password_hash

import app as app_module


class FakeCursor:
    def __init__(self, db):
        self.db = db
        self._row = None

    def execute(self, sql, params=()):
        sql_n = " ".join(sql.split()).lower()
        self.db.queries.append((sql_n, params))
        self._row = None
        if sql_n.startswith("select") and "from users" in sql_n:
            email = params[0]
            u = self.db.users.get(email)
            if u is None:
                self._row = None
            elif "password_hash" in sql_n:
                self._row = (u["id"], u["name"], u["surname"], email, u["hash"], u["role"])
            elif "role_id" in sql_n:
                self._row = (u["id"], u["name"], u["surname"], email, u["role"])
            else:
                self._row = (u["id"],)
        elif sql_n.startswith("insert into users"):
            name, surname, email, h, role = params
            self.db.users[email] = {"id": len(self.db.users) + 1, "name": name,
                                    "surname": surname, "hash": h, "role": role}
        elif sql_n.startswith("delete"):
            self.db.deleted.append(sql_n)

    def fetchone(self):
        return self._row

    def fetchall(self):
        return []

    def close(self):
        pass


class FakeConn:
    def __init__(self, db):
        self.db = db

    def cursor(self, *a, **k):
        return FakeCursor(self.db)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


class FakeDB:
    def __init__(self):
        self.queries = []
        self.deleted = []
        self.users = {
            "admin@motas.test": {"id": 1, "name": "Admin", "surname": "User",
                                  "hash": generate_password_hash("adminpass123"), "role": 1},
            "user@motas.test": {"id": 2, "name": "Normal", "surname": "User",
                                 "hash": generate_password_hash("userpass123"), "role": 2},
        }


@pytest.fixture
def db(monkeypatch):
    fake = FakeDB()
    monkeypatch.setattr(app_module, "get_db_connection", lambda: FakeConn(fake))
    return fake


@pytest.fixture
def app(db):
    a = app_module.app
    a.config.update(TESTING=True)
    app_module.limiter.reset()
    return a


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def csrf_client(app):
    """CSRF korumasının açık olduğu (TESTING'de varsayılan kapalı) istemci."""
    app.config["WTF_CSRF_ENABLED"] = True
    yield app.test_client()


def csrf_token(client, path="/login"):
    import re
    html = client.get(path).get_data(as_text=True)
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert m, f"{path} sayfasında csrf_token yok"
    return m.group(1)


def login_as(client, email, password):
    token = csrf_token(client)
    return client.post("/login", data={"email": email, "password": password, "csrf_token": token})
