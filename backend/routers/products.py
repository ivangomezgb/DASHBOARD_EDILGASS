from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.database import get_connection, log_activity
from backend.schemas import ProductCreate, ProductUpdate, StockAdjustRequest
from backend.security import get_current_user, require_admin

router = APIRouter(prefix="/api/products", tags=["Inventario y Productos"])


@router.get("")
def list_products(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    low_stock_only: bool = Query(default=False),
    include_inactive: bool = Query(default=False),
    current_user: dict = Depends(get_current_user),
):
    """List EDILGASS products and inventory status."""
    clauses = []
    params: list = []

    if not include_inactive:
        clauses.append("is_active = 1")
    if search and search.strip():
        term = f"%{search.strip()}%"
        clauses.append("(sku LIKE ? OR name LIKE ? OR description LIKE ?)")
        params.extend([term, term, term])
    if category and category != "Todas":
        clauses.append("category = ?")
        params.append(category)
    if low_stock_only:
        clauses.append("category != 'Servicios' AND stock <= min_stock")

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with get_connection() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM products
            {where_sql}
            ORDER BY category ASC, name ASC
            """,
            params,
        ).fetchall()

        low_count = conn.execute(
            """
            SELECT COUNT(*) FROM products
            WHERE is_active = 1 AND category != 'Servicios' AND stock <= min_stock
            """
        ).fetchone()[0]

    items = []
    for r in rows:
        item = dict(r)
        item["is_active"] = bool(item["is_active"])
        item["low_stock"] = item["category"] != "Servicios" and item["stock"] <= item["min_stock"]
        items.append(item)

    return {"items": items, "low_stock_count": int(low_count)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, current_user: dict = Depends(require_admin)):
    """Create a new product in the EDILGASS catalog (admin only)."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sku_clean = payload.sku.strip().upper()

    with get_connection() as conn:
        existing = conn.execute("SELECT id FROM products WHERE sku = ?", (sku_clean,)).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Ya existe un producto con SKU '{sku_clean}'.",
            )

        cur = conn.execute(
            """
            INSERT INTO products (sku, name, category, description, unit_price, stock, min_stock, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                sku_clean,
                payload.name.strip(),
                payload.category,
                (payload.description or "").strip(),
                round(payload.unit_price, 2),
                payload.stock,
                payload.min_stock,
                now_str,
            ),
        )
        prod_id = cur.lastrowid
        log_activity(conn, current_user["id"], "Producto creado", f"{payload.name.strip()} ({sku_clean}) agregado.")
        conn.commit()
        created = conn.execute("SELECT * FROM products WHERE id = ?", (prod_id,)).fetchone()

    item = dict(created)
    item["is_active"] = bool(item["is_active"])
    return {"product": item}


@router.put("/{product_id}")
def update_product(
    product_id: int,
    payload: ProductUpdate,
    current_user: dict = Depends(require_admin),
):
    """Update product fields (admin only)."""
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado.")

        new_sku = payload.sku.strip().upper() if payload.sku else existing["sku"]
        if new_sku != existing["sku"]:
            dup = conn.execute(
                "SELECT id FROM products WHERE sku = ? AND id != ?",
                (new_sku, product_id),
            ).fetchone()
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"El SKU '{new_sku}' ya está en uso.",
                )

        new_name = payload.name.strip() if payload.name else existing["name"]
        new_cat = payload.category or existing["category"]
        new_desc = payload.description.strip() if payload.description is not None else existing["description"]
        new_price = round(payload.unit_price, 2) if payload.unit_price is not None else existing["unit_price"]
        new_stock = payload.stock if payload.stock is not None else existing["stock"]
        new_min = payload.min_stock if payload.min_stock is not None else existing["min_stock"]
        new_active = int(payload.is_active) if payload.is_active is not None else existing["is_active"]

        conn.execute(
            """
            UPDATE products
            SET sku = ?, name = ?, category = ?, description = ?, unit_price = ?, stock = ?, min_stock = ?, is_active = ?
            WHERE id = ?
            """,
            (new_sku, new_name, new_cat, new_desc, new_price, new_stock, new_min, new_active, product_id),
        )
        log_activity(conn, current_user["id"], "Producto actualizado", f"{new_name} ({new_sku}) modificado.")
        conn.commit()
        updated = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()

    item = dict(updated)
    item["is_active"] = bool(item["is_active"])
    return {"product": item}


@router.patch("/{product_id}/stock")
def adjust_stock(
    product_id: int,
    payload: StockAdjustRequest,
    current_user: dict = Depends(require_admin),
):
    """Adjust stock by delta or set exact stock level (admin only)."""
    if payload.delta is None and payload.set_stock is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debes indicar 'delta' o 'set_stock'.",
        )

    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado.")

        new_stock = payload.set_stock if payload.set_stock is not None else existing["stock"] + int(payload.delta)
        if new_stock < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El stock no puede ser negativo.",
            )

        conn.execute("UPDATE products SET stock = ? WHERE id = ?", (new_stock, product_id))
        log_activity(
            conn,
            current_user["id"],
            "Ajuste de inventario",
            f"Stock de {existing['name']} actualizado de {existing['stock']} a {new_stock}.",
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()

    item = dict(updated)
    item["is_active"] = bool(item["is_active"])
    return {"product": item}


@router.delete("/{product_id}")
def delete_product(product_id: int, current_user: dict = Depends(require_admin)):
    """Soft-delete if product has sales history, or hard-delete otherwise (admin only)."""
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no encontrado.")

        used_count = conn.execute(
            "SELECT COUNT(*) FROM sale_items WHERE product_id = ?",
            (product_id,),
        ).fetchone()[0]

        if used_count > 0:
            conn.execute("UPDATE products SET is_active = 0 WHERE id = ?", (product_id,))
            log_activity(conn, current_user["id"], "Producto archivado", f"{existing['name']} desactivado.")
            conn.commit()
            return {"message": "Producto archivado porque tiene ventas históricas.", "soft_deleted": True}

        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        log_activity(conn, current_user["id"], "Producto eliminado", f"{existing['name']} eliminado.")
        conn.commit()
        return {"message": "Producto eliminado permanentemente.", "soft_deleted": False}
