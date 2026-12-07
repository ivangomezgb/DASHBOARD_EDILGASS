from datetime import datetime
from math import ceil
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.database import get_connection, log_activity
from backend.schemas import SaleCreate, SaleStatusUpdate
from backend.security import get_current_user, require_admin

router = APIRouter(prefix="/api/sales", tags=["Ventas"])


def _fetch_sale_detail(conn, sale_id: int) -> Optional[dict]:
    sale = conn.execute(
        """
        SELECT
            s.*,
            c.full_name AS customer_name,
            c.email AS customer_email,
            c.phone AS customer_phone,
            c.address AS customer_address,
            c.zone AS customer_zone,
            c.customer_type AS customer_type,
            c.accessibility_needs AS customer_accessibility_needs,
            c.preferred_contact AS customer_preferred_contact,
            c.priority_delivery AS customer_priority_delivery,
            u.full_name AS seller_name,
            u.email AS seller_email
        FROM sales s
        JOIN customers c ON c.id = s.customer_id
        JOIN users u ON u.id = s.seller_id
        WHERE s.id = ?
        """,
        (sale_id,),
    ).fetchone()

    if sale is None:
        return None

    items = [
        dict(r)
        for r in conn.execute(
            """
            SELECT
                si.id,
                si.product_id,
                si.product_name,
                si.quantity,
                si.unit_price,
                si.line_total,
                p.sku,
                p.category
            FROM sale_items si
            LEFT JOIN products p ON p.id = si.product_id
            WHERE si.sale_id = ?
            ORDER BY si.id ASC
            """,
            (sale_id,),
        ).fetchall()
    ]

    return {
        "id": sale["id"],
        "invoice_number": sale["invoice_number"],
        "subtotal": sale["subtotal"],
        "tax": sale["tax"],
        "total": sale["total"],
        "payment_method": sale["payment_method"],
        "status": sale["status"],
        "delivery_address": sale["delivery_address"] or sale["customer_address"],
        "notes": sale["notes"] or "",
        "created_at": sale["created_at"],
        "customer": {
            "id": sale["customer_id"],
            "full_name": sale["customer_name"],
            "email": sale["customer_email"],
            "phone": sale["customer_phone"],
            "address": sale["customer_address"],
            "zone": sale["customer_zone"],
            "customer_type": sale["customer_type"],
            "accessibility_needs": sale["customer_accessibility_needs"],
            "preferred_contact": sale["customer_preferred_contact"],
            "priority_delivery": bool(sale["customer_priority_delivery"]),
        },
        "seller": {
            "id": sale["seller_id"],
            "full_name": sale["seller_name"],
            "email": sale["seller_email"],
        },
        "items": items,
    }


def _generate_invoice_number(conn) -> str:
    year_str = datetime.now().strftime("%Y")
    prefix = f"EG-{year_str}-"
    row = conn.execute(
        "SELECT invoice_number FROM sales WHERE invoice_number LIKE ? ORDER BY id DESC LIMIT 1",
        (f"{prefix}%",),
    ).fetchone()
    if row:
        try:
            seq = int(row["invoice_number"].split("-")[-1]) + 1
        except ValueError:
            seq = conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0] + 1
    else:
        seq = 1
    return f"{prefix}{seq:04d}"


@router.get("")
def list_sales(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    payment_method: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    """List sales with multi-criteria filtering, summary totals, and pagination."""
    clauses = []
    params: list = []

    if search and search.strip():
        term = f"%{search.strip()}%"
        clauses.append("(s.invoice_number LIKE ? OR c.full_name LIKE ? OR u.full_name LIKE ?)")
        params.extend([term, term, term])
    if status_filter and status_filter != "Todos":
        clauses.append("s.status = ?")
        params.append(status_filter)
    if payment_method and payment_method != "Todos":
        clauses.append("s.payment_method = ?")
        params.append(payment_method)
    if date_from:
        clauses.append("s.created_at >= ?")
        params.append(f"{date_from} 00:00:00")
    if date_to:
        clauses.append("s.created_at <= ?")
        params.append(f"{date_to} 23:59:59")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection() as conn:
        summary_row = conn.execute(
            f"""
            SELECT
                COUNT(*) AS total_count,
                COALESCE(SUM(CASE WHEN s.status != 'Cancelada' THEN s.total ELSE 0 END), 0) AS total_amount,
                COALESCE(SUM(CASE WHEN s.status = 'Completada' THEN 1 ELSE 0 END), 0) AS completed_count,
                COALESCE(SUM(CASE WHEN s.status = 'Pendiente' THEN 1 ELSE 0 END), 0) AS pending_count,
                COALESCE(SUM(CASE WHEN s.status = 'En Ruta' THEN 1 ELSE 0 END), 0) AS in_route_count,
                COALESCE(SUM(CASE WHEN s.status = 'Cancelada' THEN 1 ELSE 0 END), 0) AS cancelled_count
            FROM sales s
            JOIN customers c ON c.id = s.customer_id
            JOIN users u ON u.id = s.seller_id
            {where_sql}
            """,
            params,
        ).fetchone()

        total = int(summary_row["total_count"] or 0)
        total_pages = max(1, ceil(total / page_size))
        offset = (page - 1) * page_size

        rows = conn.execute(
            f"""
            SELECT
                s.id,
                s.invoice_number,
                s.subtotal,
                s.tax,
                s.total,
                s.payment_method,
                s.status,
                s.delivery_address,
                s.created_at,
                c.id AS customer_id,
                c.full_name AS customer_name,
                c.zone AS customer_zone,
                u.full_name AS seller_name,
                (SELECT COALESCE(SUM(quantity), 0) FROM sale_items si WHERE si.sale_id = s.id) AS items_count
            FROM sales s
            JOIN customers c ON c.id = s.customer_id
            JOIN users u ON u.id = s.seller_id
            {where_sql}
            ORDER BY s.created_at DESC, s.id DESC
            LIMIT ? OFFSET ?
            """,
            [*params, page_size, offset],
        ).fetchall()

    return {
        "items": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "summary": {
            "total_amount": round(float(summary_row["total_amount"] or 0), 2),
            "completed_count": int(summary_row["completed_count"] or 0),
            "pending_count": int(summary_row["pending_count"] or 0),
            "in_route_count": int(summary_row["in_route_count"] or 0),
            "cancelled_count": int(summary_row["cancelled_count"] or 0),
        },
    }


@router.get("/{sale_id}")
def get_sale_detail(sale_id: int, current_user: dict = Depends(get_current_user)):
    """Return full details for a single sale including customer, seller, and line items."""
    with get_connection() as conn:
        detail = _fetch_sale_detail(conn, sale_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Venta no encontrada.")
    return detail


@router.post("", status_code=status.HTTP_201_CREATED)
def create_sale(payload: SaleCreate, current_user: dict = Depends(get_current_user)):
    """Create a new sale, validate & deduct product stock, and log activity."""
    with get_connection() as conn:
        customer = conn.execute(
            "SELECT id, full_name, address FROM customers WHERE id = ?",
            (payload.customer_id,),
        ).fetchone()
        if customer is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado.")

        # Aggregate quantities per product_id in case the same product appears twice
        qty_by_product: dict[int, int] = {}
        for item in payload.items:
            qty_by_product[item.product_id] = qty_by_product.get(item.product_id, 0) + item.quantity

        resolved_items = []
        subtotal = 0.0

        for product_id, qty in qty_by_product.items():
            product = conn.execute(
                "SELECT id, name, category, unit_price, stock, is_active FROM products WHERE id = ?",
                (product_id,),
            ).fetchone()
            if product is None or not product["is_active"]:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Producto ID {product_id} no disponible.",
                )

            if payload.status != "Cancelada" and product["category"] != "Servicios":
                if product["stock"] < qty:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Stock insuficiente para '{product['name']}' (disponible: {product['stock']}, solicitado: {qty}).",
                    )

            line_total = round(float(product["unit_price"]) * qty, 2)
            subtotal += line_total
            resolved_items.append((product, qty, line_total))

        subtotal = round(subtotal, 2)
        tax = round(subtotal * payload.tax_rate, 2)
        total = round(subtotal + tax, 2)
        invoice_number = _generate_invoice_number(conn)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        delivery_address = (payload.delivery_address or "").strip() or customer["address"]

        cur = conn.execute(
            """
            INSERT INTO sales (
                invoice_number, customer_id, seller_id, subtotal, tax, total,
                payment_method, status, delivery_address, notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                invoice_number,
                customer["id"],
                current_user["id"],
                subtotal,
                tax,
                total,
                payload.payment_method,
                payload.status,
                delivery_address,
                (payload.notes or "").strip(),
                now_str,
            ),
        )
        sale_id = cur.lastrowid

        for product, qty, line_total in resolved_items:
            conn.execute(
                """
                INSERT INTO sale_items (sale_id, product_id, product_name, quantity, unit_price, line_total)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (sale_id, product["id"], product["name"], qty, product["unit_price"], line_total),
            )
            if payload.status != "Cancelada" and product["category"] != "Servicios":
                conn.execute(
                    "UPDATE products SET stock = stock - ? WHERE id = ?",
                    (qty, product["id"]),
                )

        log_activity(
            conn,
            current_user["id"],
            "Nueva venta",
            f"Factura {invoice_number} para {customer['full_name']} por {total:,.0f}.",
        )
        conn.commit()
        detail = _fetch_sale_detail(conn, sale_id)

    return detail


@router.patch("/{sale_id}/status")
def update_sale_status(
    sale_id: int,
    payload: SaleStatusUpdate,
    current_user: dict = Depends(get_current_user),
):
    """Update sale status, restoring or deducting stock when toggling Cancelada."""
    with get_connection() as conn:
        sale = conn.execute("SELECT * FROM sales WHERE id = ?", (sale_id,)).fetchone()
        if sale is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Venta no encontrada.")

        old_status = sale["status"]
        new_status = payload.status
        if old_status == new_status:
            return _fetch_sale_detail(conn, sale_id)

        items = conn.execute(
            """
            SELECT si.product_id, si.quantity, p.name, p.category, p.stock
            FROM sale_items si
            JOIN products p ON p.id = si.product_id
            WHERE si.sale_id = ?
            """,
            (sale_id,),
        ).fetchall()

        if old_status != "Cancelada" and new_status == "Cancelada":
            # Restore stock
            for item in items:
                if item["category"] != "Servicios":
                    conn.execute(
                        "UPDATE products SET stock = stock + ? WHERE id = ?",
                        (item["quantity"], item["product_id"]),
                    )
        elif old_status == "Cancelada" and new_status != "Cancelada":
            # Validate and re-deduct stock
            for item in items:
                if item["category"] != "Servicios" and item["stock"] < item["quantity"]:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Stock insuficiente para reactivar '{item['name']}' (disponible: {item['stock']}).",
                    )
            for item in items:
                if item["category"] != "Servicios":
                    conn.execute(
                        "UPDATE products SET stock = stock - ? WHERE id = ?",
                        (item["quantity"], item["product_id"]),
                    )

        conn.execute("UPDATE sales SET status = ? WHERE id = ?", (new_status, sale_id))
        log_activity(
            conn,
            current_user["id"],
            "Estado de venta",
            f"{sale['invoice_number']} cambió de {old_status} a {new_status}.",
        )
        conn.commit()
        detail = _fetch_sale_detail(conn, sale_id)

    return detail


@router.delete("/{sale_id}")
def delete_sale(sale_id: int, current_user: dict = Depends(require_admin)):
    """Delete a sale (admin only), restoring stock first if not cancelled."""
    with get_connection() as conn:
        sale = conn.execute("SELECT * FROM sales WHERE id = ?", (sale_id,)).fetchone()
        if sale is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Venta no encontrada.")

        if sale["status"] != "Cancelada":
            items = conn.execute(
                """
                SELECT si.product_id, si.quantity, p.category
                FROM sale_items si
                JOIN products p ON p.id = si.product_id
                WHERE si.sale_id = ?
                """,
                (sale_id,),
            ).fetchall()
            for item in items:
                if item["category"] != "Servicios":
                    conn.execute(
                        "UPDATE products SET stock = stock + ? WHERE id = ?",
                        (item["quantity"], item["product_id"]),
                    )

        conn.execute("DELETE FROM sales WHERE id = ?", (sale_id,))
        log_activity(
            conn,
            current_user["id"],
            "Venta eliminada",
            f"Factura {sale['invoice_number']} eliminada del registro.",
        )
        conn.commit()

    return {"message": f"Venta {sale['invoice_number']} eliminada."}
