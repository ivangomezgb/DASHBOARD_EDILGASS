from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.database import get_connection, log_activity
from backend.schemas import CustomerCreate, CustomerUpdate, UserCreate, UserUpdate
from backend.security import get_current_user, hash_password, require_admin

router = APIRouter(tags=["Clientes y Usuarios"])


# --- Customers & New Users ---
@router.get("/api/customers")
def list_customers(
    search: Optional[str] = Query(default=None),
    customer_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    only_new_days: Optional[int] = Query(default=None, ge=1, le=365),
    priority_only: bool = Query(default=False),
    current_user: dict = Depends(get_current_user),
):
    """List customers with purchase aggregates and new-customer KPIs."""
    clauses = []
    params: list = []

    if search and search.strip():
        term = f"%{search.strip()}%"
        clauses.append("(c.full_name LIKE ? OR c.email LIKE ? OR c.phone LIKE ? OR c.zone LIKE ?)")
        params.extend([term, term, term, term])
    if customer_type and customer_type != "Todos":
        clauses.append("c.customer_type = ?")
        params.append(customer_type)
    if status_filter and status_filter != "Todos":
        clauses.append("c.status = ?")
        params.append(status_filter)
    if only_new_days is not None:
        cutoff = (datetime.now() - timedelta(days=only_new_days)).strftime("%Y-%m-%d 00:00:00")
        clauses.append("c.created_at >= ?")
        params.append(cutoff)
    if priority_only:
        clauses.append("(c.priority_delivery = 1 OR c.accessibility_needs != 'Ninguna')")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    cutoff_7d = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d 00:00:00")
    cutoff_30d = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d 00:00:00")

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT
                c.*,
                COUNT(CASE WHEN s.status != 'Cancelada' THEN s.id END) AS sales_count,
                COALESCE(SUM(CASE WHEN s.status != 'Cancelada' THEN s.total ELSE 0 END), 0) AS total_spent,
                MAX(s.created_at) AS last_purchase_at
            FROM customers c
            LEFT JOIN sales s ON s.customer_id = c.id
            {where_sql}
            GROUP BY c.id
            ORDER BY c.created_at DESC, c.id DESC
            """,
            params,
        ).fetchall()

        kpis_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_customers,
                COALESCE(SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END), 0) AS new_7d,
                COALESCE(SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END), 0) AS new_30d,
                COALESCE(SUM(CASE WHEN status = 'Activo' THEN 1 ELSE 0 END), 0) AS active_customers
            FROM customers
            """,
            (cutoff_7d, cutoff_30d),
        ).fetchone()

    items = []
    for r in rows:
        item = dict(r)
        item["is_new_7d"] = item["created_at"] >= cutoff_7d
        item["total_spent"] = round(float(item["total_spent"] or 0), 2)
        item["priority_delivery"] = bool(item.get("priority_delivery", 0))
        items.append(item)

    return {
        "items": items,
        "kpis": {
            "total_customers": int(kpis_row["total_customers"] or 0),
            "new_7d": int(kpis_row["new_7d"] or 0),
            "new_30d": int(kpis_row["new_30d"] or 0),
            "active_customers": int(kpis_row["active_customers"] or 0),
        },
    }


@router.post("/api/customers", status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreate, current_user: dict = Depends(get_current_user)):
    """Register a new customer in EDILGASS."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM customers WHERE email = ?",
            (payload.email,),
        ).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un cliente registrado con ese correo.",
            )

        cur = conn.execute(
            """
            INSERT INTO customers (
                full_name, email, phone, address, zone, customer_type, status,
                accessibility_needs, preferred_contact, priority_delivery, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.full_name.strip(),
                payload.email,
                payload.phone.strip(),
                payload.address.strip(),
                payload.zone.strip(),
                payload.customer_type,
                payload.status,
                (payload.accessibility_needs or "Ninguna").strip(),
                (payload.preferred_contact or "Teléfono").strip(),
                int(bool(payload.priority_delivery)),
                now_str,
            ),
        )
        cust_id = cur.lastrowid
        log_activity(conn, current_user["id"], "Nuevo cliente", f"Cliente {payload.full_name.strip()} creado.")
        conn.commit()
        created = conn.execute("SELECT * FROM customers WHERE id = ?", (cust_id,)).fetchone()

    customer_dict = dict(created)
    customer_dict["priority_delivery"] = bool(customer_dict.get("priority_delivery", 0))
    return {"customer": customer_dict}


@router.put("/api/customers/{customer_id}")
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    current_user: dict = Depends(get_current_user),
):
    """Update customer profile information."""
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado.")

        if payload.email and payload.email != existing["email"]:
            dup = conn.execute(
                "SELECT id FROM customers WHERE email = ? AND id != ?",
                (payload.email, customer_id),
            ).fetchone()
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Ese correo electrónico ya pertenece a otro cliente.",
                )

        updates = {
            "full_name": payload.full_name.strip() if payload.full_name else existing["full_name"],
            "email": payload.email if payload.email else existing["email"],
            "phone": payload.phone.strip() if payload.phone else existing["phone"],
            "address": payload.address.strip() if payload.address else existing["address"],
            "zone": payload.zone.strip() if payload.zone else existing["zone"],
            "customer_type": payload.customer_type or existing["customer_type"],
            "status": payload.status or existing["status"],
            "accessibility_needs": (
                payload.accessibility_needs.strip()
                if payload.accessibility_needs is not None
                else existing["accessibility_needs"]
            ),
            "preferred_contact": (
                payload.preferred_contact.strip()
                if payload.preferred_contact is not None
                else existing["preferred_contact"]
            ),
            "priority_delivery": (
                int(payload.priority_delivery)
                if payload.priority_delivery is not None
                else existing["priority_delivery"]
            ),
        }

        conn.execute(
            """
            UPDATE customers
            SET full_name = ?, email = ?, phone = ?, address = ?, zone = ?, customer_type = ?, status = ?,
                accessibility_needs = ?, preferred_contact = ?, priority_delivery = ?
            WHERE id = ?
            """,
            (
                updates["full_name"],
                updates["email"],
                updates["phone"],
                updates["address"],
                updates["zone"],
                updates["customer_type"],
                updates["status"],
                updates["accessibility_needs"],
                updates["preferred_contact"],
                updates["priority_delivery"],
                customer_id,
            ),
        )
        log_activity(conn, current_user["id"], "Cliente actualizado", f"Datos de {updates['full_name']} actualizados.")
        conn.commit()
        updated = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()

    customer_dict = dict(updated)
    customer_dict["priority_delivery"] = bool(customer_dict.get("priority_delivery", 0))
    return {"customer": customer_dict}


@router.delete("/api/customers/{customer_id}")
def delete_customer(customer_id: int, current_user: dict = Depends(require_admin)):
    """Delete a customer only if they have no sales history (admin only)."""
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado.")

        sales_count = conn.execute(
            "SELECT COUNT(*) FROM sales WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()[0]
        if sales_count > 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No se puede eliminar un cliente con historial de ventas. Márcalo como Inactivo.",
            )

        conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
        log_activity(conn, current_user["id"], "Cliente eliminado", f"Cliente {existing['full_name']} eliminado.")
        conn.commit()

    return {"message": "Cliente eliminado correctamente."}


# --- Staff Users ---
@router.get("/api/users")
def list_staff_users(current_user: dict = Depends(get_current_user)):
    """List system staff users without password hashes, including sales performance."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                u.id,
                u.full_name,
                u.email,
                u.role,
                u.phone,
                u.is_active,
                u.last_login,
                u.created_at,
                COUNT(CASE WHEN s.status != 'Cancelada' THEN s.id END) AS sales_count,
                COALESCE(SUM(CASE WHEN s.status != 'Cancelada' THEN s.total ELSE 0 END), 0) AS total_revenue
            FROM users u
            LEFT JOIN sales s ON s.seller_id = u.id
            GROUP BY u.id
            ORDER BY u.created_at DESC, u.id ASC
            """
        ).fetchall()

    items = []
    for r in rows:
        item = dict(r)
        item["is_active"] = bool(item["is_active"])
        item["total_revenue"] = round(float(item["total_revenue"] or 0), 2)
        items.append(item)

    return {"items": items}


@router.post("/api/users", status_code=status.HTTP_201_CREATED)
def create_staff_user(payload: UserCreate, current_user: dict = Depends(require_admin)):
    """Create a new admin or vendor user (admin only)."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    pw_hash = hash_password(payload.password)

    with get_connection() as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (payload.email,)).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un usuario con ese correo electrónico.",
            )

        cur = conn.execute(
            """
            INSERT INTO users (full_name, email, password_hash, role, phone, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, 1, ?)
            """,
            (payload.full_name, payload.email, pw_hash, payload.role, payload.phone or "", now_str),
        )
        new_id = cur.lastrowid
        log_activity(
            conn,
            current_user["id"],
            "Usuario staff creado",
            f"{payload.full_name} agregado con rol {payload.role}.",
        )
        conn.commit()
        created = conn.execute(
            """
            SELECT id, full_name, email, role, phone, is_active, last_login, created_at
            FROM users WHERE id = ?
            """,
            (new_id,),
        ).fetchone()

    user_dict = dict(created)
    user_dict["is_active"] = bool(user_dict["is_active"])
    return {"user": user_dict}


@router.patch("/api/users/{user_id}")
def update_staff_user(
    user_id: int,
    payload: UserUpdate,
    current_user: dict = Depends(require_admin),
):
    """Update a staff user's role, active status, or details (admin only)."""
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado.")

        if user_id == current_user["id"]:
            if payload.is_active is False:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No puedes desactivar tu propia cuenta.",
                )
            if payload.role and payload.role != "admin":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="No puedes quitarte el rol de administrador.",
                )

        new_name = payload.full_name.strip() if payload.full_name else existing["full_name"]
        new_phone = payload.phone if payload.phone is not None else existing["phone"]
        new_role = payload.role if payload.role is not None else existing["role"]
        new_active = int(payload.is_active) if payload.is_active is not None else existing["is_active"]

        conn.execute(
            """
            UPDATE users
            SET full_name = ?, phone = ?, role = ?, is_active = ?
            WHERE id = ?
            """,
            (new_name, new_phone, new_role, new_active, user_id),
        )
        log_activity(
            conn,
            current_user["id"],
            "Usuario staff actualizado",
            f"Permisos/datos de {new_name} actualizados.",
        )
        conn.commit()

        updated = conn.execute(
            """
            SELECT id, full_name, email, role, phone, is_active, last_login, created_at
            FROM users WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

    user_dict = dict(updated)
    user_dict["is_active"] = bool(user_dict["is_active"])
    return {"user": user_dict}
