from datetime import datetime

from fastapi import APIRouter, Depends

from backend.database import get_connection, log_activity
from backend.schemas import AccessibilityPrefsUpdate
from backend.security import get_current_user

router = APIRouter(prefix="/api/accessibility", tags=["Accesibilidad e Inclusión"])

DEFAULT_PREFS = {
    "font_scale": 100,
    "high_contrast": False,
    "dyslexia_font": False,
    "reduced_motion": False,
    "color_blind_mode": "none",
    "focus_highlight": True,
    "line_spacing": "normal",
    "screen_reader_announcements": True,
    "voice_reading": False,
}

WCAG_CHECKLIST = [
    {
        "criterion": "Contraste Alto WCAG AAA",
        "code": "1.4.6",
        "description": "Paleta de alto contraste y bordes reforzados para baja visión.",
        "status": "Activo",
    },
    {
        "criterion": "Escalado Tipográfico 90%–140%",
        "code": "1.4.4",
        "description": "Redimensionamiento fluido sin pérdida de contenido ni superposición.",
        "status": "Activo",
    },
    {
        "criterion": "Filtros para Daltonismo",
        "code": "1.4.1",
        "description": "Modos Protanopía, Deuteranopía, Tritanopía y escala de grises.",
        "status": "Activo",
    },
    {
        "criterion": "Tipografía Lectura Fácil / Dislexia",
        "code": "1.4.12",
        "description": "Espaciado ampliado entre letras, palabras y líneas para lectura cómoda.",
        "status": "Activo",
    },
    {
        "criterion": "Reducción de Movimiento",
        "code": "2.3.3",
        "description": "Desactivación inmediata de transiciones y animaciones visuales.",
        "status": "Activo",
    },
    {
        "criterion": "Navegación Completa por Teclado y Skip Link",
        "code": "2.1.1 / 2.4.1",
        "description": "Atajos Alt+1..6, Alt+A, foco visible reforzado y salto al contenido principal.",
        "status": "Activo",
    },
    {
        "criterion": "Anuncios ARIA Live para Lectores",
        "code": "4.1.3",
        "description": "Región aria-live para anunciar cambios de vista y acciones clave.",
        "status": "Activo",
    },
    {
        "criterion": "Lectura en Voz Alta (Web Speech API)",
        "code": "Asistencia",
        "description": "Síntesis de voz en español para resúmenes, KPIs y notificaciones.",
        "status": "Activo",
    },
]


def _row_to_prefs(row) -> dict:
    if row is None:
        return dict(DEFAULT_PREFS)
    return {
        "font_scale": int(row["font_scale"]),
        "high_contrast": bool(row["high_contrast"]),
        "dyslexia_font": bool(row["dyslexia_font"]),
        "reduced_motion": bool(row["reduced_motion"]),
        "color_blind_mode": row["color_blind_mode"],
        "focus_highlight": bool(row["focus_highlight"]),
        "line_spacing": row["line_spacing"],
        "screen_reader_announcements": bool(row["screen_reader_announcements"]),
        "voice_reading": bool(row["voice_reading"]),
    }


@router.get("/preferences")
def get_accessibility_preferences(current_user: dict = Depends(get_current_user)):
    """Return saved accessibility preferences for the authenticated user."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM user_accessibility_prefs WHERE user_id = ?",
            (current_user["id"],),
        ).fetchone()
    return {"preferences": _row_to_prefs(row)}


@router.put("/preferences")
def update_accessibility_preferences(
    payload: AccessibilityPrefsUpdate,
    current_user: dict = Depends(get_current_user),
):
    """Persist accessibility preferences for the authenticated user."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO user_accessibility_prefs (
                user_id, font_scale, high_contrast, dyslexia_font, reduced_motion,
                color_blind_mode, focus_highlight, line_spacing,
                screen_reader_announcements, voice_reading, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                font_scale = excluded.font_scale,
                high_contrast = excluded.high_contrast,
                dyslexia_font = excluded.dyslexia_font,
                reduced_motion = excluded.reduced_motion,
                color_blind_mode = excluded.color_blind_mode,
                focus_highlight = excluded.focus_highlight,
                line_spacing = excluded.line_spacing,
                screen_reader_announcements = excluded.screen_reader_announcements,
                voice_reading = excluded.voice_reading,
                updated_at = excluded.updated_at
            """,
            (
                current_user["id"],
                payload.font_scale,
                int(payload.high_contrast),
                int(payload.dyslexia_font),
                int(payload.reduced_motion),
                payload.color_blind_mode,
                int(payload.focus_highlight),
                payload.line_spacing,
                int(payload.screen_reader_announcements),
                int(payload.voice_reading),
                now_str,
            ),
        )
        log_activity(
            conn,
            current_user["id"],
            "Accesibilidad",
            f"Preferencias de accesibilidad actualizadas por {current_user['full_name']}.",
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM user_accessibility_prefs WHERE user_id = ?",
            (current_user["id"],),
        ).fetchone()
    return {"preferences": _row_to_prefs(row)}


@router.post("/preferences/reset")
def reset_accessibility_preferences(current_user: dict = Depends(get_current_user)):
    """Reset accessibility preferences back to default values."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO user_accessibility_prefs (
                user_id, font_scale, high_contrast, dyslexia_font, reduced_motion,
                color_blind_mode, focus_highlight, line_spacing,
                screen_reader_announcements, voice_reading, updated_at
            )
            VALUES (?, 100, 0, 0, 0, 'none', 1, 'normal', 1, 0, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                font_scale = 100,
                high_contrast = 0,
                dyslexia_font = 0,
                reduced_motion = 0,
                color_blind_mode = 'none',
                focus_highlight = 1,
                line_spacing = 'normal',
                screen_reader_announcements = 1,
                voice_reading = 0,
                updated_at = excluded.updated_at
            """,
            (current_user["id"], now_str),
        )
        conn.commit()
    return {"preferences": dict(DEFAULT_PREFS)}


@router.get("/inclusion/summary")
def get_inclusion_summary(current_user: dict = Depends(get_current_user)):
    """Return inclusion KPIs, priority customers, active priority orders, and WCAG checklist."""
    with get_connection() as conn:
        total_customers = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        priority_rows = conn.execute(
            """
            SELECT
                id, full_name, email, phone, address, zone, customer_type,
                accessibility_needs, preferred_contact, priority_delivery, status
            FROM customers
            WHERE priority_delivery = 1 OR accessibility_needs != 'Ninguna'
            ORDER BY priority_delivery DESC, full_name ASC
            """
        ).fetchall()

        needs_breakdown = [
            {"need": r["need"], "count": int(r["count"])}
            for r in conn.execute(
                """
                SELECT accessibility_needs AS need, COUNT(*) AS count
                FROM customers
                WHERE accessibility_needs != 'Ninguna'
                GROUP BY accessibility_needs
                ORDER BY count DESC
                """
            ).fetchall()
        ]

        contact_breakdown = [
            {"channel": r["channel"], "count": int(r["count"])}
            for r in conn.execute(
                """
                SELECT preferred_contact AS channel, COUNT(*) AS count
                FROM customers
                GROUP BY preferred_contact
                ORDER BY count DESC
                """
            ).fetchall()
        ]

        active_priority_sales = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    s.id,
                    s.invoice_number,
                    s.total,
                    s.status,
                    s.created_at,
                    c.full_name AS customer_name,
                    c.zone AS customer_zone,
                    c.accessibility_needs,
                    c.preferred_contact
                FROM sales s
                JOIN customers c ON c.id = s.customer_id
                WHERE c.priority_delivery = 1 AND s.status IN ('Pendiente', 'En Ruta')
                ORDER BY s.created_at DESC
                """
            ).fetchall()
        ]

    priority_customers_list = []
    for r in priority_rows:
        item = dict(r)
        item["priority_delivery"] = bool(item["priority_delivery"])
        priority_customers_list.append(item)

    priority_count = len(priority_customers_list)
    inclusion_pct = round((priority_count / total_customers) * 100.0, 1) if total_customers > 0 else 0.0

    return {
        "kpis": {
            "priority_customers": priority_count,
            "total_customers": int(total_customers),
            "inclusion_pct": inclusion_pct,
            "active_priority_orders": len(active_priority_sales),
            "accessible_channels_count": len(contact_breakdown),
        },
        "needs_breakdown": needs_breakdown,
        "contact_breakdown": contact_breakdown,
        "priority_customers_list": priority_customers_list,
        "active_priority_sales": active_priority_sales,
        "wcag_checklist": WCAG_CHECKLIST,
    }
