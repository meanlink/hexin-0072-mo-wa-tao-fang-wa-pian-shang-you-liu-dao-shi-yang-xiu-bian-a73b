import os
import sys
from pathlib import Path

import fakeredis
import pytest
from embedded_postgres import PostgresServer

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

_PGDATA = Path("/tmp/mowa-pgdata")
JWT_SECRET = "test-secret-test-secret-test-secret-0123456789"


@pytest.fixture(scope="session")
def pg_server():
    server = PostgresServer(_PGDATA)
    yield server


@pytest.fixture(scope="session")
def db_url(pg_server):
    import psycopg
    from psycopg.rows import dict_row

    admin = pg_server.get_uri()
    with psycopg.connect(admin, row_factory=dict_row, autocommit=True) as conn:
        conn.execute("DROP DATABASE IF EXISTS mowa_test")
        conn.execute("CREATE DATABASE mowa_test")
        conn.execute("ALTER SYSTEM SET full_page_writes=off")
        conn.execute("SELECT pg_reload_conf()")
    url = admin.replace("/postgres?", "/mowa_test?")
    with psycopg.connect(url, row_factory=dict_row, autocommit=True) as conn:
        conn.execute("ALTER DATABASE mowa_test SET synchronous_commit=off")
    os.environ.setdefault("DATABASE_URL", url)
    os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
    os.environ.setdefault("PROJECT_ID", "mowa-test")
    os.environ.setdefault("JWT_SECRET", JWT_SECRET)
    os.environ["SEED_DEMO"] = "false"
    return url


@pytest.fixture(scope="session", autouse=True)
def _bootstrap(db_url):
    """会话级建表 + 种子数据，保证不经过 app 夹具的纯领域测试也有完整 schema。"""
    from core import readiness
    from core.bootstrap import migrate
    from core.db import transaction
    from core.passwords import encode_password
    from domain.seed import seed

    readiness.cache = fakeredis.FakeStrictRedis()
    migrate()
    with transaction() as conn:
        seed(conn)
        for role in ("admin", "operator", "viewer"):
            conn.execute(
                "INSERT INTO users(username,password,role) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                (role, encode_password(f"{role}-pw"), role),
            )


@pytest.fixture(scope="session")
def app(db_url):
    from main import app as fastapi_app

    return fastapi_app


@pytest.fixture()
async def client(app):
    import httpx

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture()
def conn(db_url):
    """autocommit 连接：API 请求各自独立短事务，本连接不长期持锁。"""
    import psycopg
    from psycopg.rows import dict_row

    connection = psycopg.connect(db_url, row_factory=dict_row, autocommit=True)
    yield connection
    connection.close()


@pytest.fixture()
def clean(conn):
    conn.execute(
        "TRUNCATE trimming_notes, flow_scans, flow_predictions, trim_trials, "
        "trim_work_tags, jobs RESTART IDENTITY CASCADE"
    )


def token(user_id):
    import jwt
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "iss": "mowa-test", "iat": now, "exp": now + timedelta(hours=2)},
        JWT_SECRET, algorithm="HS256",
    )


@pytest.fixture()
def auth(conn):
    rows = conn.execute("SELECT id, username, role FROM users ORDER BY id").fetchall()
    return {r["username"]: token(r["id"]) for r in rows}
