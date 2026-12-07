import pytest
from fastapi.testclient import TestClient

from backend.database import init_db
from main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_edilgass.db"
    monkeypatch.setenv("EDILGASS_DB_PATH", str(db_file))
    init_db()
    with TestClient(app) as test_client:
        yield test_client


def _auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def test_health_and_frontend(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    home = client.get("/")
    assert home.status_code == 200
    assert "EDILGASS" in home.text


def test_login_register_and_duplicate_email(client):
    # Bad password
    bad = client.post("/api/auth/login", json={"email": "admin@edilgass.com", "password": "wrong"})
    assert bad.status_code == 401

    # Valid admin & seller logins
    admin_data = _login(client, "admin@edilgass.com", "Admin123!")
    assert admin_data["user"]["role"] == "admin"
    assert "access_token" in admin_data

    seller_data = _login(client, "vendedor@edilgass.com", "Ventas123!")
    assert seller_data["user"]["role"] == "vendedor"

    # Register new user
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Mariana Duarte",
            "email": "mariana@edilgass.com",
            "password": "Password123!",
            "phone": "+57 300 111 2233",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["role"] == "vendedor"

    # Duplicate email blocked
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Otra Persona",
            "email": "mariana@edilgass.com",
            "password": "Password123!",
        },
    )
    assert dup.status_code == 409


def test_role_permissions_admin_vs_seller(client):
    seller = _login(client, "vendedor@edilgass.com", "Ventas123!")
    admin = _login(client, "admin@edilgass.com", "Admin123!")

    # Seller cannot create staff users or products
    res_user = client.post(
        "/api/users",
        headers=_auth_header(seller["access_token"]),
        json={
            "full_name": "Usuario Bloqueado",
            "email": "bloqueado@edilgass.com",
            "password": "Password123!",
            "role": "vendedor",
        },
    )
    assert res_user.status_code == 403

    res_prod = client.post(
        "/api/products",
        headers=_auth_header(seller["access_token"]),
        json={
            "sku": "EDG-TEST-01",
            "name": "Producto Restringido",
            "category": "Accesorios",
            "unit_price": 15000,
            "stock": 10,
            "min_stock": 2,
        },
    )
    assert res_prod.status_code == 403

    # Admin can create staff user & product
    ok_user = client.post(
        "/api/users",
        headers=_auth_header(admin["access_token"]),
        json={
            "full_name": "Nuevo Vendedor",
            "email": "nuevo.vendedor@edilgass.com",
            "password": "Password123!",
            "role": "vendedor",
        },
    )
    assert ok_user.status_code == 201

    ok_prod = client.post(
        "/api/products",
        headers=_auth_header(admin["access_token"]),
        json={
            "sku": "EDG-TEST-01",
            "name": "Válvula de Seguridad Pro",
            "category": "Accesorios",
            "unit_price": 25000,
            "stock": 12,
            "min_stock": 3,
        },
    )
    assert ok_prod.status_code == 201
    assert ok_prod.json()["product"]["sku"] == "EDG-TEST-01"


def test_dashboard_summary_ranges(client):
    token = _login(client, "admin@edilgass.com", "Admin123!")["access_token"]
    for rng in ("7d", "30d", "90d", "12m"):
        res = client.get(f"/api/dashboard/summary?range={rng}", headers=_auth_header(token))
        assert res.status_code == 200
        body = res.json()
        assert body["range"] == rng
        assert "total_revenue" in body["kpis"]
        assert "new_customers" in body["kpis"]
        assert len(body["sales_series"]) > 0
        assert len(body["top_products"]) > 0
        assert len(body["recent_customers"]) > 0


def test_sales_lifecycle_and_stock_restoration(client):
    token = _login(client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    # List sales with filter
    sales_list = client.get("/api/sales?status=Completada", headers=headers)
    assert sales_list.status_code == 200
    assert sales_list.json()["total"] > 0

    # Check initial stock of product 2 (Cilindro GLP 20 lb, stock=64)
    prods = client.get("/api/products", headers=headers).json()["items"]
    target_prod = next(p for p in prods if p["sku"] == "EDG-CIL-20")
    initial_stock = target_prod["stock"]

    customers = client.get("/api/customers", headers=headers).json()["items"]
    customer_id = customers[0]["id"]

    # Create sale of 3 units with 19% tax
    create_res = client.post(
        "/api/sales",
        headers=headers,
        json={
            "customer_id": customer_id,
            "payment_method": "Transferencia",
            "status": "Completada",
            "tax_rate": 0.19,
            "items": [{"product_id": target_prod["id"], "quantity": 3}],
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    expected_subtotal = round(target_prod["unit_price"] * 3, 2)
    expected_tax = round(expected_subtotal * 0.19, 2)
    assert created["subtotal"] == expected_subtotal
    assert created["total"] == round(expected_subtotal + expected_tax, 2)

    # Verify stock decreased by 3
    prods_after = client.get("/api/products", headers=headers).json()["items"]
    prod_after = next(p for p in prods_after if p["id"] == target_prod["id"])
    assert prod_after["stock"] == initial_stock - 3

    # Fetch detail endpoint
    detail = client.get(f"/api/sales/{created['id']}", headers=headers)
    assert detail.status_code == 200
    assert len(detail.json()["items"]) == 1

    # Cancel sale -> stock must restore exactly
    cancel = client.patch(
        f"/api/sales/{created['id']}/status",
        headers=headers,
        json={"status": "Cancelada"},
    )
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "Cancelada"

    prods_restored = client.get("/api/products", headers=headers).json()["items"]
    prod_restored = next(p for p in prods_restored if p["id"] == target_prod["id"])
    assert prod_restored["stock"] == initial_stock

    # Reactivate to En Ruta -> deducts stock again, then delete -> restores stock
    reactivate = client.patch(
        f"/api/sales/{created['id']}/status",
        headers=headers,
        json={"status": "En Ruta"},
    )
    assert reactivate.status_code == 200

    delete_res = client.delete(f"/api/sales/{created['id']}", headers=headers)
    assert delete_res.status_code == 200

    prods_final = client.get("/api/products", headers=headers).json()["items"]
    prod_final = next(p for p in prods_final if p["id"] == target_prod["id"])
    assert prod_final["stock"] == initial_stock


def test_customers_and_inventory_adjustments(client):
    token = _login(client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    # Create new customer
    cust_res = client.post(
        "/api/customers",
        headers=headers,
        json={
            "full_name": "Café Nuevo Horizonte",
            "email": "contacto@nuevohorizonte.co",
            "phone": "+57 310 555 8899",
            "address": "Calle 50 #20-10",
            "zone": "Norte",
            "customer_type": "Comercial",
            "status": "Activo",
        },
    )
    assert cust_res.status_code == 201
    cust_id = cust_res.json()["customer"]["id"]

    # Filter only_new_days=7 should include the new customer
    new_custs = client.get("/api/customers?only_new_days=7", headers=headers).json()["items"]
    assert any(c["id"] == cust_id for c in new_custs)

    # Update customer
    upd = client.put(
        f"/api/customers/{cust_id}",
        headers=headers,
        json={"zone": "Centro", "status": "Activo"},
    )
    assert upd.status_code == 200
    assert upd.json()["customer"]["zone"] == "Centro"

    # Adjust product stock & prevent negative stock
    prods = client.get("/api/products", headers=headers).json()["items"]
    p = next(x for x in prods if x["sku"] == "EDG-ACC-REG")
    adj_ok = client.patch(f"/api/products/{p['id']}/stock", headers=headers, json={"delta": 5})
    assert adj_ok.status_code == 200
    assert adj_ok.json()["product"]["stock"] == p["stock"] + 5

    adj_bad = client.patch(f"/api/products/{p['id']}/stock", headers=headers, json={"delta": -9999})
    assert adj_bad.status_code == 400


def test_reports_overview_and_csv_exports(client):
    token = _login(client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    overview = client.get("/api/reports/overview?range=30d", headers=headers)
    assert overview.status_code == 200
    assert len(overview.json()["seller_leaderboard"]) >= 3

    for endpoint, expected_header in (
        ("/api/reports/export/sales.csv", "Factura"),
        ("/api/reports/export/customers.csv", "Nombre"),
        ("/api/reports/export/inventory.csv", "SKU"),
    ):
        res = client.get(endpoint, headers=headers)
        assert res.status_code == 200
        assert "text/csv" in res.headers["content-type"]
        assert expected_header in res.text


def test_accessibility_preferences_and_reset(client):
    token = _login(client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    # Default preferences
    get_res = client.get("/api/accessibility/preferences", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["preferences"]["font_scale"] == 100
    assert get_res.json()["preferences"]["high_contrast"] is False

    # Update & persist preferences
    put_res = client.put(
        "/api/accessibility/preferences",
        headers=headers,
        json={
            "font_scale": 130,
            "high_contrast": True,
            "dyslexia_font": True,
            "reduced_motion": True,
            "color_blind_mode": "deuteranopia",
            "focus_highlight": True,
            "line_spacing": "wide",
            "screen_reader_announcements": True,
            "voice_reading": True,
        },
    )
    assert put_res.status_code == 200
    prefs = put_res.json()["preferences"]
    assert prefs["font_scale"] == 130
    assert prefs["high_contrast"] is True
    assert prefs["color_blind_mode"] == "deuteranopia"
    assert prefs["line_spacing"] == "wide"

    # Verify persisted on subsequent GET
    get_again = client.get("/api/accessibility/preferences", headers=headers)
    assert get_again.status_code == 200
    assert get_again.json()["preferences"]["font_scale"] == 130
    assert get_again.json()["preferences"]["voice_reading"] is True

    # Reset preferences
    reset_res = client.post("/api/accessibility/preferences/reset", headers=headers)
    assert reset_res.status_code == 200
    assert reset_res.json()["preferences"]["font_scale"] == 100
    assert reset_res.json()["preferences"]["high_contrast"] is False
    assert reset_res.json()["preferences"]["color_blind_mode"] == "none"


def test_inclusion_summary_priority_customers_and_sales_detail(client):
    token = _login(client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    summary = client.get("/api/accessibility/inclusion/summary", headers=headers)
    assert summary.status_code == 200
    body = summary.json()
    assert body["kpis"]["priority_customers"] >= 6
    assert len(body["wcag_checklist"]) >= 8

    # Create priority customer with accessibility needs
    cust_res = client.post(
        "/api/customers",
        headers=headers,
        json={
            "full_name": "Don Ernesto Gómez",
            "email": "ernesto.gomez@example.com",
            "phone": "+57 310 999 0011",
            "address": "Calle 12 #34-56",
            "zone": "Sur",
            "customer_type": "Residencial",
            "status": "Activo",
            "accessibility_needs": "Movilidad reducida",
            "preferred_contact": "WhatsApp / Texto",
            "priority_delivery": True,
        },
    )
    assert cust_res.status_code == 201
    cust = cust_res.json()["customer"]
    assert cust["priority_delivery"] is True
    assert cust["accessibility_needs"] == "Movilidad reducida"

    # Filter priority_only=true
    prio_list = client.get("/api/customers?priority_only=true", headers=headers).json()["items"]
    assert any(c["id"] == cust["id"] for c in prio_list)

    # Create a sale for this priority customer & inspect sale detail
    prod_id = client.get("/api/products", headers=headers).json()["items"][0]["id"]
    sale_res = client.post(
        "/api/sales",
        headers=headers,
        json={
            "customer_id": cust["id"],
            "payment_method": "Efectivo",
            "status": "En Ruta",
            "items": [{"product_id": prod_id, "quantity": 1}],
        },
    )
    assert sale_res.status_code == 201
    sale_detail = client.get(f"/api/sales/{sale_res.json()['id']}", headers=headers).json()
    assert sale_detail["customer"]["priority_delivery"] is True
    assert sale_detail["customer"]["accessibility_needs"] == "Movilidad reducida"
    assert sale_detail["customer"]["preferred_contact"] == "WhatsApp / Texto"


def test_idempotent_db_migration_on_legacy_customers_table(tmp_path, monkeypatch):
    import sqlite3

    legacy_db = tmp_path / "legacy_edilgass.db"
    conn = sqlite3.connect(str(legacy_db))
    conn.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            phone TEXT DEFAULT '',
            is_active INTEGER NOT NULL DEFAULT 1,
            last_login TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            zone TEXT NOT NULL,
            customer_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Activo',
            created_at TEXT NOT NULL
        );
        """
    )
    conn.commit()
    conn.close()

    monkeypatch.setenv("EDILGASS_DB_PATH", str(legacy_db))
    init_db()

    verify_conn = sqlite3.connect(str(legacy_db))
    cols = {row[1] for row in verify_conn.execute("PRAGMA table_info(customers)").fetchall()}
    tables = {
        row[0]
        for row in verify_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    verify_conn.close()

    assert {"accessibility_needs", "preferred_contact", "priority_delivery"}.issubset(cols)
    assert "user_accessibility_prefs" in tables
