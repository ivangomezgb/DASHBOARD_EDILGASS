import csv
import io
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from backend.database import get_connection
from backend.security import get_current_user

router = APIRouter(prefix="/api/reports", tags=["Reportes"])

RANGE_DAYS = {
    "7d": 7,
    "30d": 30,
    "90d": 90,
    "12m": 365,
}


def _csv_response(filename: str, headers: list[str], rows: list[list]) -> StreamingResponse:
    buf = io.StringIO()
    buf.write("\ufeff")  # UTF-8 BOM for clean Excel compatibility
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/overview")
def get_reports_overview(
    range_param: Literal["7d", "30d", "90d", "12m"] = Query(default="30d", alias="range"),
    current_user: dict = Depends(get_current_user),
):
    """Return seller leaderboard, zone breakdown, category breakdown, and executive summary."""
    days = RANGE_DAYS[range_param]
    start_dt = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d 00:00:00")

    with get_connection() as conn:
        exec_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_orders,
                COALESCE(SUM(CASE WHEN status != 'Cancelada' THEN total ELSE 0 END), 0) AS total_revenue,
                COALESCE(SUM(CASE WHEN status = 'Cancelada' THEN 1 ELSE 0 END), 0) AS cancelled_orders,
                COALESCE(AVG(CASE WHEN status != 'Cancelada' THEN total END), 0) AS avg_ticket
            FROM sales
            WHERE created_at >= ?
            """,
            (start_dt,),
        ).fetchone()

        seller_leaderboard = [
            {
                "id": r["id"],
                "full_name": r["full_name"],
                "role": r["role"],
                "sales_count": int(r["sales_count"]),
                "revenue": round(float(r["revenue"]), 2),
                "avg_ticket": round(float(r["avg_ticket"]), 2),
            }
            for r in conn.execute(
                """
                SELECT
                    u.id,
                    u.full_name,
                    u.role,
                    COUNT(CASE WHEN s.status != 'Cancelada' THEN s.id END) AS sales_count,
                    COALESCE(SUM(CASE WHEN s.status != 'Cancelada' THEN s.total ELSE 0 END), 0) AS revenue,
                    COALESCE(AVG(CASE WHEN s.status != 'Cancelada' THEN s.total END), 0) AS avg_ticket
                FROM users u
                LEFT JOIN sales s ON s.seller_id = u.id AND s.created_at >= ?
                GROUP BY u.id, u.full_name, u.role
                ORDER BY revenue DESC
                """,
                (start_dt,),
            ).fetchall()
        ]

        zone_breakdown = [
            {
                "zone": r["zone"],
                "sales_count": int(r["sales_count"]),
                "revenue": round(float(r["revenue"]), 2),
            }
            for r in conn.execute(
                """
                SELECT
                    c.zone,
                    COUNT(s.id) AS sales_count,
                    COALESCE(SUM(s.total), 0) AS revenue
                FROM sales s
                JOIN customers c ON c.id = s.customer_id
                WHERE s.created_at >= ? AND s.status != 'Cancelada'
                GROUP BY c.zone
                ORDER BY revenue DESC
                """,
                (start_dt,),
            ).fetchall()
        ]

        category_breakdown = [
            {
                "category": r["category"],
                "units_sold": int(r["units_sold"]),
                "revenue": round(float(r["revenue"]), 2),
            }
            for r in conn.execute(
                """
                SELECT
                    p.category,
                    COALESCE(SUM(si.quantity), 0) AS units_sold,
                    COALESCE(SUM(si.line_total), 0) AS revenue
                FROM sale_items si
                JOIN sales s ON s.id = si.sale_id
                JOIN products p ON p.id = si.product_id
                WHERE s.created_at >= ? AND s.status != 'Cancelada'
                GROUP BY p.category
                ORDER BY revenue DESC
                """,
                (start_dt,),
            ).fetchall()
        ]

    return {
        "range": range_param,
        "summary": {
            "total_orders": int(exec_row["total_orders"] or 0),
            "total_revenue": round(float(exec_row["total_revenue"] or 0), 2),
            "cancelled_orders": int(exec_row["cancelled_orders"] or 0),
            "avg_ticket": round(float(exec_row["avg_ticket"] or 0), 2),
        },
        "seller_leaderboard": seller_leaderboard,
        "zone_breakdown": zone_breakdown,
        "category_breakdown": category_breakdown,
    }


@router.get("/export/sales.csv")
def export_sales_csv(current_user: dict = Depends(get_current_user)):
    """Export sales history as a UTF-8 CSV file."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                s.invoice_number,
                s.created_at,
                c.full_name AS customer_name,
                c.zone,
                u.full_name AS seller_name,
                s.payment_method,
                s.status,
                s.subtotal,
                s.tax,
                s.total,
                s.delivery_address
            FROM sales s
            JOIN customers c ON c.id = s.customer_id
            JOIN users u ON u.id = s.seller_id
            ORDER BY s.created_at DESC
            """
        ).fetchall()

    headers = [
        "Factura",
        "Fecha",
        "Cliente",
        "Zona",
        "Vendedor",
        "Metodo de Pago",
        "Estado",
        "Subtotal",
        "IVA",
        "Total",
        "Direccion de Entrega",
    ]
    data = [[r[col] for col in range(len(headers))] for r in rows]
    return _csv_response("edilgass_ventas.csv", headers, data)


@router.get("/export/customers.csv")
def export_customers_csv(current_user: dict = Depends(get_current_user)):
    """Export customers list with total purchases as a UTF-8 CSV file."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                c.id,
                c.full_name,
                c.email,
                c.phone,
                c.address,
                c.zone,
                c.customer_type,
                c.status,
                c.created_at,
                COUNT(CASE WHEN s.status != 'Cancelada' THEN s.id END) AS sales_count,
                COALESCE(SUM(CASE WHEN s.status != 'Cancelada' THEN s.total ELSE 0 END), 0) AS total_spent
            FROM customers c
            LEFT JOIN sales s ON s.customer_id = c.id
            GROUP BY c.id
            ORDER BY c.created_at DESC
            """
        ).fetchall()

    headers = [
        "ID",
        "Nombre",
        "Correo",
        "Telefono",
        "Direccion",
        "Zona",
        "Tipo",
        "Estado",
        "Fecha Registro",
        "Compras",
        "Total Gastado",
    ]
    data = [[r[col] for col in range(len(headers))] for r in rows]
    return _csv_response("edilgass_clientes.csv", headers, data)


@router.get("/export/inventory.csv")
def export_inventory_csv(current_user: dict = Depends(get_current_user)):
    """Export EDILGASS product inventory as a UTF-8 CSV file."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT sku, name, category, unit_price, stock, min_stock,
                   CASE WHEN is_active = 1 THEN 'Activo' ELSE 'Inactivo' END AS estado
            FROM products
            ORDER BY category ASC, name ASC
            """
        ).fetchall()

    headers = ["SKU", "Producto", "Categoria", "Precio Unitario", "Stock Actual", "Stock Minimo", "Estado"]
    data = [[r[col] for col in range(len(headers))] for r in rows]
    return _csv_response("edilgass_inventario.csv", headers, data)
