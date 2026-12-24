from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, Condition, SessionToken, User
from app.security import verify_password
from app.utils import utcnow


def _register(client, username: str = "auth_user", password: str = "Auth12345!", display_name: str = "认证用户"):
    return client.post(
        "/api/auth/register",
        json={"username": username, "password": password, "display_name": display_name},
    )


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_register_validation_duplicate_and_password_hash(client, db_session):
    invalid_username = _register(client, username="中文账号")
    assert invalid_username.status_code == 422
    assert "账号仅支持" in invalid_username.text

    short_password = _register(client, username="short_pass", password="123")
    assert short_password.status_code == 422

    created = _register(client, username="Operator_01", password="Secret123!", display_name="   ")
    assert created.status_code == 200, created.text
    payload = created.json()
    assert payload["created"] is True
    assert payload["user"]["username"] == "operator_01"
    assert payload["user"]["display_name"] == "operator_01"
    assert payload["token"]

    set_cookie = created.headers.get("set-cookie", "")
    assert "cmm_session=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie

    duplicate = _register(client, username="OPERATOR_01", password="Another123!")
    assert duplicate.status_code == 409

    user = db_session.scalar(select(User).where(User.username == "operator_01"))
    assert user is not None
    assert user.password_hash != "Secret123!"
    assert user.password_hash.startswith("pbkdf2_sha256$310000$")
    assert verify_password("Secret123!", user.password_hash)
    assert not verify_password("WrongPassword!", user.password_hash)

    sessions = list(db_session.scalars(select(SessionToken).where(SessionToken.user_id == user.id)).all())
    assert len(sessions) == 1
    assert sessions[0].token_hash != payload["token"]
    assert len(sessions[0].token_hash) == 64


def test_login_cookie_bearer_and_query_token(client):
    created = _register(client, username="cookie_user", password="Cookie123!")
    assert created.status_code == 200

    # The register response sets the HttpOnly cookie, so cookie auth works without a header.
    assert client.get("/api/auth/me").status_code == 200

    wrong = client.post("/api/auth/login", json={"username": "cookie_user", "password": "wrong-pass"})
    assert wrong.status_code == 401
    assert "账号或密码不正确" in wrong.json()["detail"]

    login = client.post("/api/auth/login", json={"username": "COOKIE_USER", "password": "Cookie123!"})
    assert login.status_code == 200
    token = login.json()["token"]

    cookie_me = client.get("/api/auth/me")
    assert cookie_me.status_code == 200

    bearer_me = client.get("/api/auth/me", headers=_bearer(token))
    assert bearer_me.status_code == 200

    client.cookies.clear()
    client.headers.pop("Authorization", None)
    assert client.get("/api/auth/me").status_code == 401
    query_me = client.get(f"/api/auth/me?token={token}")
    assert query_me.status_code == 200
    assert query_me.json()["user"]["username"] == "cookie_user"


def test_expired_session_is_rejected_and_deleted(client, db_session):
    created = _register(client, username="expired_user", password="Expire123!")
    assert created.status_code == 200
    token = created.json()["token"]
    session_row = db_session.scalar(select(SessionToken))
    session_row.expires_at = utcnow() - timedelta(seconds=1)
    db_session.commit()

    client.cookies.clear()
    response = client.get("/api/auth/me", headers=_bearer(token))
    assert response.status_code == 401
    assert "登录已失效" in response.json()["detail"]
    db_session.expire_all()
    assert db_session.scalar(select(SessionToken)) is None


def test_logout_revokes_session_and_clears_cookie(client, db_session):
    created = _register(client, username="logout_user", password="Logout123!")
    assert created.status_code == 200
    token = created.json()["token"]
    response = client.post("/api/auth/logout", headers=_bearer(token))
    assert response.status_code == 200
    assert "cmm_session=" in response.headers.get("set-cookie", "")
    client.cookies.clear()
    assert client.get("/api/auth/me", headers=_bearer(token)).status_code == 401
    assert db_session.scalar(select(SessionToken)) is None


def test_open_registration_and_shared_library(client):
    first = _register(client, username="shared_user_1", password="Shared123!")
    assert first.status_code == 200
    token1 = first.json()["token"]
    created = client.post(
        "/api/conditions",
        headers=_bearer(token1),
        json={"name": "共享条件", "filters": {"category": "食品饮料"}},
    )
    assert created.status_code == 200

    second = _register(client, username="shared_user_2", password="Shared123!")
    assert second.status_code == 200
    token2 = second.json()["token"]
    listed = client.get("/api/conditions", headers=_bearer(token2))
    assert listed.status_code == 200
    assert [item["name"] for item in listed.json()["items"]] == ["共享条件"]


def test_unauthenticated_protected_routes_return_401(client):
    protected = [
        ("GET", "/api/auth/me"),
        ("GET", "/api/conditions"),
        ("GET", "/api/dashboard"),
        ("GET", "/api/jobs"),
        ("GET", "/api/schema"),
        ("GET", "/api/settings"),
        ("GET", "/api/target/status"),
        ("GET", "/api/schedules"),
        ("GET", "/api/videos"),
        ("GET", "/api/videos/export"),
    ]
    for method, path in protected:
        response = client.request(method, path)
        assert response.status_code == 401, f"{method} {path} returned {response.status_code}"
    assert client.get("/api/health").status_code == 200


def test_audit_log_records_auth_and_condition_changes(registered_client, db_session):
    condition = registered_client.post(
        "/api/conditions",
        json={"name": "审计条件", "filters": {"category": "美妆护肤"}},
    )
    assert condition.status_code == 200
    cid = condition.json()["condition"]["id"]
    updated = registered_client.put(
        f"/api/conditions/{cid}",
        json={"name": "审计条件-改名", "filters": {"category": "美妆护肤"}},
    )
    assert updated.status_code == 200
    deleted = registered_client.delete(f"/api/conditions/{cid}")
    assert deleted.status_code == 200

    actions = {row.action for row in db_session.scalars(select(AuditLog)).all()}
    assert {"register", "create_condition", "update_condition", "delete_condition"} <= actions
    logs = registered_client.get("/api/audit-logs")
    assert logs.status_code == 200
    assert any(item["action"] == "create_condition" for item in logs.json()["items"])
    assert "Auth" not in str([item["detail"] for item in logs.json()["items"]])
