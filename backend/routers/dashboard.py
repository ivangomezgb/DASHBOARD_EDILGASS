from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query

from backend.database import get_connection
from backend.security import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])

RANGE_DAYS = {
    "7d": 7,
    "30d": 30,
    "90d": 90,
    "12m": 365,
}

SPANISH_MONTHS = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


def _pct_delta(current: float, previous: float) -> float:
    if previous == 0:
        return 100.0 if current > 0 else 0.0
    return round(((current - previous) / previous) * 100.0, 1)


@router.get("/summary")
def get_dashboard_summary(
    range_param: Literal["7d", "30d", "90d", "12m"] = Query(default="30d", alias="range"),
    current_user: dict = Depends(get_current_user),
):
    """Return KPIs, time series, payment breakdown, top products, new customers, and alerts."""
    days = RANGE_DAYS[range_param]
    now = datetime.now()
    curr_start = (now - timedelta(days=days)).strftime("%Y-%m-%d 00:00:00")
    prev_start = (now - timedelta(days=days * 2)).strftime("%Y-%m-%d 00:00:00")
    now_end = now.strftime("%Y-%m-%d 23:59:59")

    with get_connection() as conn:
        # Current period sales metrics (non-cancelled for revenue)
        curr_sales_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_sales,
                COALESCE(SUM(CASE WHEN status != 'Cancelada' THEN total ELSE 0 END), 0) AS total_revenue,
                COALESCE(SUM(CASE WHEN status = 'Completada' THEN 1 ELSE 0 END), 0) AS completed_sales,
                COALESCE(SUM(CASE WHEN status != 'Cancelada' THEN 1 ELSE 0 END), 0) AS active_sales
            FROM sales
            WHERE created_at >= ? AND created_at <= ?
            """,
            (curr_start, now_end),
        ).fetchone()

        prev_sales_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_sales,
                COALESCE(SUM(CASE WHEN status != 'Cancelada' THEN total ELSE 0 END), 0) AS total_revenue,
                COALESCE(SUM(CASE WHEN status != 'Cancelada' THEN 1 ELSE 0 END), 0) AS active_sales
            FROM sales
            WHERE created_at >= ? AND created_at < ?
            """,
            (prev_start, curr_start),
        ).fetchone()

        curr_new_cust = conn.execute(
            "SELECT COUNT(*) FROM customers WHERE created_at >= ? AND created_at <= ?",
            (curr_start, now_end),
        ).fetchone()[0]

        prev_new_cust = conn.execute(
            "SELECT COUNT(*) FROM customers WHERE created_at >= ? AND created_at < ?",
            (prev_start, curr_start),
        ).fetchone()[0]

        total_customers = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        new_staff_users = conn.execute(
            "SELECT COUNT(*) FROM users WHERE created_at >= ?",
            (curr_start,),
        ).fetchone()[0]

        low_stock_products = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, sku, name, category, stock, min_stock, unit_price
                FROM products
                WHERE is_active = 1 AND category != 'Servicios' AND stock <= min_stock
                ORDER BY (stock - min_stock) ASC, stock ASC
                """
            ).fetchall()
        ]

        pending_orders_count = conn.execute(
            "SELECT COUNT(*) FROM sales WHERE status IN ('Pendiente', 'En Ruta')"
        ).fetchone()[0]

        curr_revenue = float(curr_sales_row["total_revenue"] or 0.0)
        prev_revenue = float(prev_sales_row["total_revenue"] or 0.0)
        curr_sales_count = int(curr_sales_row["total_sales"] or 0)
        prev_sales_count = int(prev_sales_row["total_sales"] or 0)
        curr_active_sales = int(curr_sales_row["active_sales"] or 0)
        prev_active_sales = int(prev_sales_row["active_sales"] or 0)

        curr_avg_ticket = round(curr_revenue / curr_active_sales, 2) if curr_active_sales > 0 else 0.0
        prev_avg_ticket = round(prev_revenue / prev_active_sales, 2) if prev_active_sales > 0 else 0.0

        # Sales series grouped by day (7d/30d/90d) or by month (12m)
        sales_series = []
        if range_param == "12m":
            rows = conn.execute(
                """
                SELECT
                    strftime('%Y-%m', created_at) AS bucket,
                    COALESCE(SUM(CASE WHEN status != 'Cancelada' THEN total ELSE 0 END), 0) AS revenue,
                    COUNT(*) AS count
                FROM sales
                WHERE created_at >= ?
                GROUP BY bucket
                ORDER BY bucket ASC
                """,
                (curr_start,),
            ).fetchall()
            bucket_map = {r["bucket"]: (float(r["revenue"]), int(r["count"])) for r in rows}

            # Build last 12 months cleanly
            year = now.year
            month = now.month
            months_list = []
            for _ in range(12):
                months_list.append((year, month))
                month -= 1
                if month == 0:
                    month = 12
                    year -= 1
            months_list.reverse()

            for y, m in months_list:
                key = f"{y:04d}-{m:02d}"
                rev, cnt = bucket_map.get(key, (0.0, 0))
                sales_series.append(
                    {
                        "label": f"{SPANISH_MONTHS[m - 1]} {str(y)[2:]}",
                        "date": key,
                        "revenue": round(rev, 2),
                        "count": cnt,
                    }
                )
        else:
            rows = conn.execute(
                """
                SELECT
                    substr(created_at, 1, 10) AS bucket,
                    COALESCE(SUM(CASE WHEN status != 'Cancelada' THEN total ELSE 0 END), 0) AS revenue,
                    COUNT(*) AS count
                FROM sales
                WHERE created_at >= ?
                GROUP BY bucket
                ORDER BY bucket ASC
                """,
                (curr_start,),
            ).fetchall()
            bucket_map = {r["bucket"]: (float(r["revenue"]), int(r["count"])) for r in rows}

            for offset in range(days - 1, -1, -1):
                day_dt = now - timedelta(days=offset)
                key = day_dt.strftime("%Y-%m-%d")
                rev, cnt = bucket_map.get(key, (0.0, 0))
                sales_series.append(
                    {
                        "label": day_dt.strftime("%d/%m"),
                        "date": key,
                        "revenue": round(rev, 2),
                        "count": cnt,
                    }
                )

        # Payment method breakdown
        payment_breakdown = [
            {
                "method": r["payment_method"],
                "total": round(float(r["total"]), 2),
                "count": int(r["count"]),
            }
            for r in conn.execute(
                """
                SELECT
                    payment_method,
                    COALESCE(SUM(total), 0) AS total,
                    COUNT(*) AS count
                FROM sales
                WHERE created_at >= ? AND status != 'Cancelada'
                GROUP BY payment_method
                ORDER BY total DESC
                """,
                (curr_start,),
            ).fetchall()
        ]

        # Top products
        top_products = [
            {
                "name": r["name"],
                "sku": r["sku"],
                "category": r["category"],
                "quantity": int(r["quantity"]),
                "revenue": round(float(r["revenue"]), 2),
            }
            for r in conn.execute(
                """
                SELECT
                    p.name AS name,
                    p.sku AS sku,
                    p.category AS category,
                    COALESCE(SUM(si.quantity), 0) AS quantity,
                    COALESCE(SUM(si.line_total), 0) AS revenue
                FROM sale_items si
                JOIN sales s ON s.id = si.sale_id
                JOIN products p ON p.id = si.product_id
                WHERE s.created_at >= ? AND s.status != 'Cancelada'
                GROUP BY p.id, p.name, p.sku, p.category
                ORDER BY revenue DESC
                LIMIT 6
                """,
                (curr_start,),
            ).fetchall()
        ]

        # Recent sales
        recent_sales = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    s.id,
                    s.invoice_number,
                    s.total,
                    s.payment_method,
                    s.status,
                    s.created_at,
                    c.full_name AS customer_name,
                    c.zone AS customer_zone,
                    u.full_name AS seller_name
                FROM sales s
                JOIN customers c ON c.id = s.customer_id
                JOIN users u ON u.id = s.seller_id
                ORDER BY s.created_at DESC, s.id DESC
                LIMIT 8
                """
            ).fetchall()
        ]

        # Recent customers
        recent_customers = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, full_name, email, phone, zone, customer_type, status, created_at
                FROM customers
                ORDER BY created_at DESC, id DESC
                LIMIT 6
                """
            ).fetchall()
        ]

        # Recent activity
        recent_activity = [
            dict(r)
            for r in conn.execute(
                """
                SELECT a.id, a.action, a.detail, a.created_at, COALESCE(u.full_name, 'Sistema') AS user_name
                FROM activity_logs a
                LEFT JOIN users u ON u.id = a.user_id
                ORDER BY a.created_at DESC, a.id DESC
                LIMIT 10
                """
            ).fetchall()
        ]

    return {
        "range": range_param,
        "kpis": {
            "total_revenue": round(curr_revenue, 2),
            "revenue_delta_pct": _pct_delta(curr_revenue, prev_revenue),
            "total_sales": curr_sales_count,
            "sales_delta_pct": _pct_delta(curr_sales_count, prev_sales_count),
            "completed_sales": int(curr_sales_row["completed_sales"] or 0),
            "new_customers": int(curr_new_cust),
            "new_customers_delta_pct": _pct_delta(curr_new_cust, prev_new_cust),
            "total_customers": int(total_customers),
            "new_staff_users": int(new_staff_users),
            "avg_ticket": curr_avg_ticket,
            "avg_ticket_delta_pct": _pct_delta(curr_avg_ticket, prev_avg_ticket),
            "low_stock_count": len(low_stock_products),
            "pending_orders_count": int(pending_orders_count),
        },
        "sales_series": sales_series,
        "payment_breakdown": payment_breakdown,
        "top_products": top_products,
        "recent_sales": recent_sales,
        "recent_customers": recent_customers,
        "low_stock_products": low_stock_products,
        "recent_activity": recent_activity,
    }
