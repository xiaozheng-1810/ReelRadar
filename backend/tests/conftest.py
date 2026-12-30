from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Must be set before importing app.config/app.main: every test session gets an
# isolated temporary data directory, database and media directory.
TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="cmm_pytest_"))
os.environ["CMM_DATA_DIR"] = str(TEST_DATA_DIR)
os.environ["CMM_NO_BROWSER"] = "1"
os.environ["CMM_DISABLE_SCHEDULER"] = "1"
# 测试会话默认关闭真实抓取闸门的限速，避免影响队列/定时等核心用例；
# 闸门本身的拦截行为由 test_crawl_gate.py 用参数化设置单独验证。
os.environ["CMM_RISK_COOLDOWN_MINUTES"] = "0"
os.environ["CMM_REAL_CRAWL_MIN_INTERVAL_MINUTES"] = "0"
os.environ["CMM_REAL_CRAWL_DAILY_LIMIT"] = "0"
os.environ["CMM_TARGET_PHONE"] = ""
os.environ["CMM_TARGET_PASSWORD"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_data():
    yield
    engine.dispose()
    shutil.rmtree(TEST_DATA_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client(clean_database):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def registered_client(client: TestClient):
    response = client.post(
        "/api/auth/register",
        json={"username": "preflight_user", "password": "Preflight123!", "display_name": "预检用户"},
    )
    assert response.status_code == 200, response.text
    token = response.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
