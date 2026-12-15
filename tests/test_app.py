import datetime

import pymysql
import pytest

from app import app as appmod


class FakeCursor:
    def __init__(self, rows=None, one=None):
        self.rows, self.one, self.executed = rows or [], one, []

    def execute(self, sql, params=None):
        self.executed.append((sql, params))

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.one

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeConn:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self):
        return self._cursor

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def client():
    appmod.app.config["TESTING"] = True
    return appmod.app.test_client()


def use_db(monkeypatch, cursor):
    monkeypatch.setattr(appmod, "connect", lambda: FakeConn(cursor))


def test_live_reports_version_and_never_touches_db(client, monkeypatch):
    def boom():
        raise AssertionError("liveness must not call the database")
    monkeypatch.setattr(appmod, "connect", boom)
    r = client.get("/api/live")
    assert r.status_code == 200
    assert r.get_json() == {"status": "alive", "version": "test-version"}


def test_ready_ok_when_db_answers(client, monkeypatch):
    use_db(monkeypatch, FakeCursor())
    assert client.get("/api/ready").status_code == 200


def test_ready_503_without_details_when_db_down(client, monkeypatch):
    def down():
        raise pymysql.err.OperationalError(2003, "can't connect")
    monkeypatch.setattr(appmod, "connect", down)
    r = client.get("/api/ready")
    assert r.status_code == 503
    assert r.get_json() == {"status": "not ready"}  # no exception names leak out


@pytest.mark.parametrize("body", [None, {}, {"name": ""}, {"name": "   "}, {"name": 5}, {"name": ["x"]}, ["name"]])
def test_add_item_rejects_bad_input(client, monkeypatch, body):
    use_db(monkeypatch, FakeCursor())
    r = client.post("/api/items", json=body)
    assert r.status_code == 400


def test_add_item_uses_a_parameterised_query_and_trims(client, monkeypatch):
    cur = FakeCursor()
    use_db(monkeypatch, cur)
    name = "  x'); DROP TABLE items; --  " + "a" * 300
    r = client.post("/api/items", json={"name": name})
    assert r.status_code == 201
    sql, params = cur.executed[0]
    assert "%s" in sql and name.strip()[:200] == params[0]
    assert len(params[0]) == 200


def test_list_items(client, monkeypatch):
    ts = datetime.datetime(2026, 12, 15, 2, 45, 40)
    use_db(monkeypatch, FakeCursor(rows=[(3, "order 1003", ts)]))
    r = client.get("/api/items")
    assert r.get_json() == {"items": [{"id": 3, "name": "order 1003", "created_at": ts.isoformat()}]}


def test_stats(client, monkeypatch):
    use_db(monkeypatch, FakeCursor(one=(3, 3)))
    assert client.get("/api/stats").get_json() == {"count": 3, "last_id": 3}


def test_whoami(client):
    assert client.get("/api/whoami").get_json()["version"] == "test-version"


def test_connect_rereads_secret_once_after_access_denied(monkeypatch):
    calls = {"secret": 0, "connect": 0}

    def fake_creds(force=False):
        calls["secret"] += 1
        return {"username": "u", "password": "new" if force else "old"}

    def fake_connect(**kw):
        calls["connect"] += 1
        if kw["password"] == "old":
            raise pymysql.err.OperationalError(1045, "Access denied")
        return "connection"

    monkeypatch.setattr(appmod, "creds", fake_creds)
    monkeypatch.setattr(appmod.pymysql, "connect", fake_connect)
    assert appmod.connect() == "connection"
    assert calls == {"secret": 2, "connect": 2}


def test_connect_does_not_retry_other_errors(monkeypatch):
    monkeypatch.setattr(appmod, "creds", lambda force=False: {"username": "u", "password": "p"})

    def fake_connect(**kw):
        raise pymysql.err.OperationalError(2003, "can't connect")

    monkeypatch.setattr(appmod.pymysql, "connect", fake_connect)
    with pytest.raises(pymysql.err.OperationalError):
        appmod.connect()


def test_connect_always_uses_verified_tls(monkeypatch):
    seen = {}
    monkeypatch.setattr(appmod, "creds", lambda force=False: {"username": "u", "password": "p"})

    def fake_connect(**kw):
        seen.update(kw)
        return "connection"

    monkeypatch.setattr(appmod.pymysql, "connect", fake_connect)
    appmod.connect()
    assert seen["ssl_ca"].endswith("global-bundle.pem")
    assert seen["ssl_verify_cert"] is True
    assert seen["ssl_verify_identity"] is True
