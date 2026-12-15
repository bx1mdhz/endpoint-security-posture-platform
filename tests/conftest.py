import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import db as dbmod  # noqa: E402
import demo_data  # noqa: E402

TODAY = "2026-12-15"


@pytest.fixture()
def conn(tmp_path):
    connection = dbmod.get_db(str(tmp_path / "test.db"))
    yield connection
    connection.close()


@pytest.fixture()
def demo_conn(conn):
    demo_data.load_demo(conn, TODAY)
    return conn


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("ENDPOINT_POSTURE_DB", str(tmp_path / "web.db"))
    import app as appmod
    # db.DEFAULT_DB is read at import; point it at the temp file.
    monkeypatch.setattr(dbmod, "DEFAULT_DB", str(tmp_path / "web.db"))
    appmod.app.config["TESTING"] = True
    with appmod.app.test_client() as test_client:
        yield test_client
