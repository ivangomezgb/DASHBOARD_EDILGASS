import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.core.management.commands.seed_edilgass import seed_database


@pytest.fixture()
def api_client(db):
    seed_database()
    return APIClient()


def _auth_header(token: str) -> dict:
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


def _login(client: APIClient, email: str, password: str) -> dict:
    res = client.post("/api/auth/login", {"email": email, "password": password}, format="json")
    assert res.status_code == 200, res.data
    return res.data


@pytest.mark.django_db
def test_health_frontend_and_admin(api_client):
    health = api_client.get("/api/health")
    assert health.status_code == 200
    assert health.data["status"] == "ok"
    assert health.data["framework"] == "Django"

    home = api_client.get("/")
    assert home.status_code == 200
    assert "EDILGASS" in home.content.decode("utf-8")

    admin_login = api_client.get("/admin/login/")
    assert admin_login.status_code == 200


@pytest.mark.django_db
def test_login_register_profile_password_and_duplicate_email(api_client):
    bad = api_client.post("/api/auth/login", {"email": "admin@edilgass.com", "password": "wrong"}, format="json")
    assert bad.status_code == 401

    admin_data = _login(api_client, "admin@edilgass.com", "Admin123!")
    assert admin_data["user"]["role"] == "admin"
    assert "access_token" in admin_data
    assert "refresh_token" in admin_data

    seller_data = _login(api_client, "vendedor@edilgass.com", "Ventas123!")
    assert seller_data["user"]["role"] == "vendedor"

    # Register
    reg = api_client.post(
        "/api/auth/register",
        {
            "full_name": "Mariana Duarte",
            "email": "mariana@edilgass.com",
            "password": "Password123!",
            "phone": "+57 300 111 2233",
        },
        format="json",
    )
    assert reg.status_code == 201
    assert reg.data["user"]["role"] == "vendedor"
    reg_headers = _auth_header(reg.data["access_token"])

    # Profile update & password change
    prof = api_client.put(
        "/api/auth/profile",
        {"full_name": "Mariana Duarte G.", "phone": "+57 300 222 3344"},
        format="json",
        **reg_headers,
    )
    assert prof.status_code == 200
    assert prof.data["user"]["full_name"] == "Mariana Duarte G."

    pwd = api_client.post(
        "/api/auth/change-password",
        {"current_password": "Password123!", "new_password": "NewPassword456!"},
        format="json",
        **reg_headers,
    )
    assert pwd.status_code == 200
    _login(api_client, "mariana@edilgass.com", "NewPassword456!")

    # Duplicate email blocked
    dup = api_client.post(
        "/api/auth/register",
        {
            "full_name": "Otra Persona",
            "email": "mariana@edilgass.com",
            "password": "Password123!",
        },
        format="json",
    )
    assert dup.status_code == 409


@pytest.mark.django_db
def test_role_permissions_admin_vs_seller(api_client):
    seller = _login(api_client, "vendedor@edilgass.com", "Ventas123!")
    admin = _login(api_client, "admin@edilgass.com", "Admin123!")

    res_user = api_client.post(
        "/api/users",
        {
            "full_name": "Usuario Bloqueado",
            "email": "bloqueado@edilgass.com",
            "password": "Password123!",
            "role": "vendedor",
        },
        format="json",
        **_auth_header(seller["access_token"]),
    )
    assert res_user.status_code == 403

    res_prod = api_client.post(
        "/api/products",
        {
            "sku": "EDG-TEST-01",
            "name": "Producto Restringido",
            "category": "Accesorios",
            "unit_price": 15000,
            "stock": 10,
            "min_stock": 2,
        },
        format="json",
        **_auth_header(seller["access_token"]),
    )
    assert res_prod.status_code == 403

    ok_user = api_client.post(
        "/api/users",
        {
            "full_name": "Nuevo Vendedor",
            "email": "nuevo.vendedor@edilgass.com",
            "password": "Password123!",
            "role": "vendedor",
        },
        format="json",
        **_auth_header(admin["access_token"]),
    )
    assert ok_user.status_code == 201

    ok_prod = api_client.post(
        "/api/products",
        {
            "sku": "EDG-TEST-01",
            "name": "Válvula de Seguridad Pro",
            "category": "Accesorios",
            "unit_price": 25000,
            "stock": 12,
            "min_stock": 3,
        },
        format="json",
        **_auth_header(admin["access_token"]),
    )
    assert ok_prod.status_code == 201
    assert ok_prod.data["product"]["sku"] == "EDG-TEST-01"


@pytest.mark.django_db
def test_dashboard_summary_ranges(api_client):
    token = _login(api_client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)
    for rng in ("7d", "30d", "90d", "12m"):
        res = api_client.get(f"/api/dashboard/summary?range={rng}", **headers)
        assert res.status_code == 200
        body = res.data
        assert body["range"] == rng
        assert "total_revenue" in body["kpis"]
        assert "new_customers" in body["kpis"]
        assert len(body["sales_series"]) > 0
        assert len(body["top_products"]) > 0
        assert len(body["recent_customers"]) > 0


@pytest.mark.django_db
def test_sales_lifecycle_and_stock_restoration(api_client):
    token = _login(api_client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    sales_list = api_client.get("/api/sales?status=Completada", **headers)
    assert sales_list.status_code == 200
    assert sales_list.data["total"] > 0

    prods = api_client.get("/api/products", **headers).data["items"]
    target_prod = next(p for p in prods if p["sku"] == "EDG-CIL-20")
    initial_stock = target_prod["stock"]

    customers = api_client.get("/api/customers", **headers).data["items"]
    customer_id = customers[0]["id"]

    create_res = api_client.post(
        "/api/sales",
        {
            "customer_id": customer_id,
            "payment_method": "Transferencia",
            "status": "Completada",
            "tax_rate": 0.19,
            "items": [{"product_id": target_prod["id"], "quantity": 3}],
        },
        format="json",
        **headers,
    )
    assert create_res.status_code == 201, create_res.data
    created = create_res.data
    expected_subtotal = round(target_prod["unit_price"] * 3, 2)
    expected_tax = round(expected_subtotal * 0.19, 2)
    assert created["subtotal"] == expected_subtotal
    assert created["total"] == round(expected_subtotal + expected_tax, 2)

    prods_after = api_client.get("/api/products", **headers).data["items"]
    prod_after = next(p for p in prods_after if p["id"] == target_prod["id"])
    assert prod_after["stock"] == initial_stock - 3

    detail = api_client.get(f"/api/sales/{created['id']}", **headers)
    assert detail.status_code == 200
    assert len(detail.data["items"]) == 1

    cancel = api_client.patch(
        f"/api/sales/{created['id']}/status",
        {"status": "Cancelada"},
        format="json",
        **headers,
    )
    assert cancel.status_code == 200
    assert cancel.data["status"] == "Cancelada"

    prods_restored = api_client.get("/api/products", **headers).data["items"]
    prod_restored = next(p for p in prods_restored if p["id"] == target_prod["id"])
    assert prod_restored["stock"] == initial_stock

    reactivate = api_client.patch(
        f"/api/sales/{created['id']}/status",
        {"status": "En Ruta"},
        format="json",
        **headers,
    )
    assert reactivate.status_code == 200

    delete_res = api_client.delete(f"/api/sales/{created['id']}", **headers)
    assert delete_res.status_code == 200

    prods_final = api_client.get("/api/products", **headers).data["items"]
    prod_final = next(p for p in prods_final if p["id"] == target_prod["id"])
    assert prod_final["stock"] == initial_stock


@pytest.mark.django_db
def test_customers_and_inventory_adjustments(api_client):
    token = _login(api_client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    cust_res = api_client.post(
        "/api/customers",
        {
            "full_name": "Café Nuevo Horizonte",
            "email": "contacto@nuevohorizonte.co",
            "phone": "+57 310 555 8899",
            "address": "Calle 50 #20-10",
            "zone": "Norte",
            "customer_type": "Comercial",
            "status": "Activo",
        },
        format="json",
        **headers,
    )
    assert cust_res.status_code == 201
    cust_id = cust_res.data["customer"]["id"]

    new_custs = api_client.get("/api/customers?only_new_days=7", **headers).data["items"]
    assert any(c["id"] == cust_id for c in new_custs)

    upd = api_client.put(
        f"/api/customers/{cust_id}",
        {"zone": "Centro", "status": "Activo"},
        format="json",
        **headers,
    )
    assert upd.status_code == 200
    assert upd.data["customer"]["zone"] == "Centro"

    prods = api_client.get("/api/products", **headers).data["items"]
    p = next(x for x in prods if x["sku"] == "EDG-ACC-REG")
    adj_ok = api_client.patch(f"/api/products/{p['id']}/stock", {"delta": 5}, format="json", **headers)
    assert adj_ok.status_code == 200
    assert adj_ok.data["product"]["stock"] == p["stock"] + 5

    adj_bad = api_client.patch(f"/api/products/{p['id']}/stock", {"delta": -9999}, format="json", **headers)
    assert adj_bad.status_code == 400


@pytest.mark.django_db
def test_reports_overview_and_csv_exports(api_client):
    token = _login(api_client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    overview = api_client.get("/api/reports/overview?range=30d", **headers)
    assert overview.status_code == 200
    assert len(overview.data["seller_leaderboard"]) >= 3

    for endpoint, expected_header in (
        ("/api/reports/export/sales.csv", "Factura"),
        ("/api/reports/export/customers.csv", "Nombre"),
        ("/api/reports/export/inventory.csv", "SKU"),
    ):
        res = api_client.get(endpoint, **headers)
        assert res.status_code == 200
        assert "text/csv" in res["Content-Type"]
        assert expected_header in res.content.decode("utf-8")


@pytest.mark.django_db
def test_accessibility_preferences_and_reset(api_client):
    token = _login(api_client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    get_res = api_client.get("/api/accessibility/preferences", **headers)
    assert get_res.status_code == 200
    assert get_res.data["preferences"]["font_scale"] == 100
    assert get_res.data["preferences"]["high_contrast"] is False

    put_res = api_client.put(
        "/api/accessibility/preferences",
        {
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
        format="json",
        **headers,
    )
    assert put_res.status_code == 200
    prefs = put_res.data["preferences"]
    assert prefs["font_scale"] == 130
    assert prefs["high_contrast"] is True
    assert prefs["color_blind_mode"] == "deuteranopia"
    assert prefs["line_spacing"] == "wide"

    get_again = api_client.get("/api/accessibility/preferences", **headers)
    assert get_again.status_code == 200
    assert get_again.data["preferences"]["font_scale"] == 130
    assert get_again.data["preferences"]["voice_reading"] is True

    reset_res = api_client.post("/api/accessibility/preferences/reset", {}, format="json", **headers)
    assert reset_res.status_code == 200
    assert reset_res.data["preferences"]["font_scale"] == 100
    assert reset_res.data["preferences"]["high_contrast"] is False
    assert reset_res.data["preferences"]["color_blind_mode"] == "none"


@pytest.mark.django_db
def test_inclusion_summary_priority_customers_and_seed_idempotence(api_client):
    token = _login(api_client, "admin@edilgass.com", "Admin123!")["access_token"]
    headers = _auth_header(token)

    summary = api_client.get("/api/accessibility/inclusion/summary", **headers)
    assert summary.status_code == 200
    body = summary.data
    assert body["kpis"]["priority_customers"] >= 6
    assert len(body["wcag_checklist"]) >= 8

    cust_res = api_client.post(
        "/api/customers",
        {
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
        format="json",
        **headers,
    )
    assert cust_res.status_code == 201
    cust = cust_res.data["customer"]
    assert cust["priority_delivery"] is True
    assert cust["accessibility_needs"] == "Movilidad reducida"

    prio_list = api_client.get("/api/customers?priority_only=true", **headers).data["items"]
    assert any(c["id"] == cust["id"] for c in prio_list)

    prod_id = api_client.get("/api/products", **headers).data["items"][0]["id"]
    sale_res = api_client.post(
        "/api/sales",
        {
            "customer_id": cust["id"],
            "payment_method": "Efectivo",
            "status": "En Ruta",
            "items": [{"product_id": prod_id, "quantity": 1}],
        },
        format="json",
        **headers,
    )
    assert sale_res.status_code == 201
    sale_detail = api_client.get(f"/api/sales/{sale_res.data['id']}", **headers).data
    assert sale_detail["customer"]["priority_delivery"] is True
    assert sale_detail["customer"]["accessibility_needs"] == "Movilidad reducida"
    assert sale_detail["customer"]["preferred_contact"] == "WhatsApp / Texto"

    # Seed idempotence check
    count_before = User.objects.count()
    assert seed_database() is False
    assert User.objects.count() == count_before
