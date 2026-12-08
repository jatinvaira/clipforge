"""Tests for authentication, workspace RBAC, tenant isolation, invites, and encrypted API keys."""
from __future__ import annotations

from tests.conftest import signup_user


def test_signup_login_and_tenant_isolation(app_client):
    u1 = signup_user(app_client, "alice@example.com", "Alice", "Alice Studio")
    u2 = signup_user(app_client, "bob@example.com", "Bob", "Bob Studio")

    ws1 = u1["workspaces"][0]["id"]
    ws2 = u2["workspaces"][0]["id"]
    h1 = {"Authorization": f"Bearer {u1['access_token']}"}
    h2 = {"Authorization": f"Bearer {u2['access_token']}"}

    # Login verification
    bad = app_client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "wrong"})
    assert bad.status_code == 401
    ok = app_client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "password123"})
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == "alice@example.com"

    # Bob cannot access Alice's workspace
    assert app_client.get(f"/api/v1/workspaces/{ws1}", headers=h2).status_code == 403
    assert app_client.get(f"/api/v1/workspaces/{ws1}/clips", headers=h2).status_code == 403
    assert app_client.get(f"/api/v1/workspaces/{ws2}", headers=h1).status_code == 403


def test_workspace_invites_and_rbac_roles(app_client):
    alice = signup_user(app_client, "owner@example.com", "Owner", "Team Agency")
    bob = signup_user(app_client, "member@example.com", "Member")
    ws_id = alice["workspaces"][0]["id"]
    h_owner = {"Authorization": f"Bearer {alice['access_token']}"}
    h_bob = {"Authorization": f"Bearer {bob['access_token']}"}

    # Invite Bob as viewer
    inv = app_client.post(
        f"/api/v1/workspaces/{ws_id}/invites",
        headers=h_owner,
        json={"email": "member@example.com", "role": "viewer"},
    )
    assert inv.status_code == 200, inv.text
    token = inv.json()["token"]

    acc = app_client.post(f"/api/v1/invites/{token}/accept", headers=h_bob)
    assert acc.status_code == 200
    assert acc.json()["role"] == "viewer"

    # Viewer can read workspace & clips, cannot create profiles or jobs
    assert app_client.get(f"/api/v1/workspaces/{ws_id}/clips", headers=h_bob).status_code == 200
    assert (
        app_client.post(
            f"/api/v1/workspaces/{ws_id}/profiles",
            headers=h_bob,
            json={"name": "Blocked Profile"},
        ).status_code
        == 403
    )

    # Promote Bob to editor
    members = app_client.get(f"/api/v1/workspaces/{ws_id}/members", headers=h_owner).json()["members"]
    bob_mem = next(m for m in members if m["email"] == "member@example.com")
    upd = app_client.patch(
        f"/api/v1/workspaces/{ws_id}/members/{bob_mem['id']}",
        headers=h_owner,
        json={"role": "editor"},
    )
    assert upd.status_code == 200
    assert upd.json()["role"] == "editor"

    # Editor can now create a custom profile
    prof = app_client.post(
        f"/api/v1/workspaces/{ws_id}/profiles",
        headers=h_bob,
        json={"name": "Tech Deep Dives", "category": "tech_demo"},
    )
    assert prof.status_code == 200, prof.text


def test_api_keys_and_byok_secrets_never_leak(app_client):
    u1 = signup_user(app_client, "dev@example.com", "Dev", "API Lab")
    u2 = signup_user(app_client, "other@example.com", "Other")
    ws1 = u1["workspaces"][0]["id"]
    ws2 = u2["workspaces"][0]["id"]
    h1 = {"Authorization": f"Bearer {u1['access_token']}"}

    k_res = app_client.post(
        f"/api/v1/workspaces/{ws1}/api-keys",
        headers=h1,
        json={"name": "CI Automation", "provider": "clipforge"},
    )
    assert k_res.status_code == 200
    raw_key = k_res.json()["api_key"]
    assert raw_key.startswith("cf_live_")

    # API key works on ws1, blocked on ws2
    assert app_client.get(f"/api/v1/workspaces/{ws1}/clips", headers={"X-API-Key": raw_key}).status_code == 200
    assert app_client.get(f"/api/v1/workspaces/{ws2}/clips", headers={"X-API-Key": raw_key}).status_code == 403

    # BYOK Gemini secret is stored encrypted and never returned in list endpoint
    byok = app_client.post(
        f"/api/v1/workspaces/{ws1}/api-keys",
        headers=h1,
        json={"name": "My Gemini", "provider": "gemini", "secret": "AIzaSySuperSecretValue12345"},
    )
    assert byok.status_code == 200
    listed = app_client.get(f"/api/v1/workspaces/{ws1}/api-keys", headers=h1).json()
    assert all("AIzaSySuperSecretValue12345" not in str(item) for item in listed)
