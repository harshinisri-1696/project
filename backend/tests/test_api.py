import os
import tempfile

# Use an isolated SQLite DB for fast unit tests when PostgreSQL is not running locally
_tmp_db = os.path.join(tempfile.gettempdir(), "peramman_test.db")
if os.path.exists(_tmp_db):
    os.remove(_tmp_db)
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db}"
os.environ["AUTO_CREATE_TABLES"] = "true"
os.environ["AUTO_SEED_DEMO_DATA"] = "true"

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402


def _login(client: TestClient, identifier: str, password: str, role: str) -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password, "role": role},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_health_and_openapi():
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        schema = client.get("/openapi.json")
        assert schema.status_code == 200
        assert "/api/v1/auth/login" in schema.json()["paths"]


def test_role_based_login_and_rbac():
    with TestClient(app) as client:
        admin_tok = _login(client, "admin@peramman.com", "admin1234", "admin")
        mgr_tok = _login(client, "M01_karthik", "manager123", "manager")
        col_tok = _login(client, "aravind_col", "collector123", "collector")

        # Admin dashboard succeeds for admin, forbidden for manager/collector
        assert client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 200
        assert client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {mgr_tok}"}).status_code == 403
        assert client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {col_tok}"}).status_code == 403

        # Manager & Collector dashboards
        assert client.get("/api/v1/manager/dashboard", headers={"Authorization": f"Bearer {mgr_tok}"}).status_code == 200
        assert client.get("/api/v1/collector/dashboard", headers={"Authorization": f"Bearer {col_tok}"}).status_code == 200


def test_branch_wizard_and_parcel_lifecycle():
    with TestClient(app) as client:
        admin_tok = _login(client, "admin@peramman.com", "admin1234", "admin")
        mgr_tok = _login(client, "M01_karthik", "manager123", "manager")
        col_tok = _login(client, "aravind_col", "collector123", "collector")

        # 1. Admin creates branch
        b_res = client.post(
            "/api/v1/admin/branches",
            headers={"Authorization": f"Bearer {admin_tok}"},
            json={
                "name": "Coimbatore Point Office",
                "code": "SVK_CBE",
                "status": "Active",
                "mobile": "+91 98422 88901",
                "email": "cbe.branch@perammanparcel.in",
                "address": "48 Avinashi Road, Gandhipuram, Coimbatore, TN",
                "city": "Coimbatore",
                "pincode": "641012",
            },
        )
        assert b_res.status_code == 201
        branch_id = b_res.json()["id"]
        assert client.get(f"/api/v1/admin/branches/{branch_id}", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 200

        # 2. Manager registers parcel & calculates charge
        calc = client.post(
            "/api/v1/manager/parcels/calculate-charge",
            headers={"Authorization": f"Bearer {mgr_tok}"},
            json={"weight_kg": 4, "length_cm": 20, "width_cm": 20, "height_cm": 15, "category": "Medium"},
        )
        assert calc.status_code == 200
        assert calc.json()["total_charge"] == 220.0

        opts = client.get("/api/v1/manager/registration-options", headers={"Authorization": f"Bearer {mgr_tok}"}).json()
        col_id = opts["collectors"][0]["id"]
        hub_id = opts["hubs"][0]["id"]

        created = client.post(
            "/api/v1/manager/parcels",
            headers={"Authorization": f"Bearer {mgr_tok}"},
            json={
                "entry_type": "Office Entry",
                "collector_id": col_id,
                "sender_name": "Ravi Kumar Traders",
                "sender_mobile": "+91 98765 43210",
                "sender_address": "18 GST Road, Guindy, Chennai 600032",
                "receiver_name": "Arun Kumar",
                "receiver_mobile": "+91 87654 32109",
                "destination_hub_id": hub_id,
                "destination_label": "Madurai Point Hub",
                "destination_address": "42 West Masi Street, Madurai",
                "product_type": "Crackers Box",
                "product_description": "Festival Assorted Pack",
                "quantity": 2,
                "weight_kg": 4,
                "length_cm": 20,
                "width_cm": 20,
                "height_cm": 15,
                "category": "Medium",
            },
        )
        assert created.status_code == 201
        parcel = created.json()
        tracking_id = parcel["tracking_id"]

        # 3. Collector scans QR and advances stage
        scan = client.post(
            "/api/v1/parcels/scan-qr",
            headers={"Authorization": f"Bearer {col_tok}"},
            json={"qr_or_tracking_id": parcel["qr_payload"]},
        )
        assert scan.status_code == 200
        assert scan.json()["tracking_id"] == tracking_id

        upd = client.post(
            f"/api/v1/parcels/{parcel['id']}/update-stage",
            headers={"Authorization": f"Bearer {col_tok}"},
            json={"next_status": "Collected / Confirmed", "location": "Sivakasi Collection Point"},
        )
        assert upd.status_code == 200
        assert upd.json()["status"] == "Collected"

        # 4. SMS/WhatsApp message logs queued for approval
        logs = client.get("/api/v1/admin/message-logs", headers={"Authorization": f"Bearer {admin_tok}"}).json()
        assert len(logs) >= 2
        assert logs[0]["provider_status"] == "Pending Approval"
