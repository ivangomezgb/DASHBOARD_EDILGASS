from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status

from backend.database import get_connection, log_activity
from backend.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)
from backend.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


def _row_to_public_user(row) -> dict:
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "role": row["role"],
        "phone": row["phone"] or "",
        "is_active": bool(row["is_active"]),
        "last_login": row["last_login"],
        "created_at": row["created_at"],
    }


@router.post("/login")
def login(payload: LoginRequest):
    """Authenticate an active user and return a JWT access token."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (payload.email,),
        ).fetchone()

        if row is None or not verify_password(payload.password, row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Correo o contraseña incorrectos.",
            )

        if not row["is_active"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tu cuenta está desactivada. Contacta al administrador.",
            )

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "UPDATE users SET last_login = ? WHERE id = ?",
            (now_str, row["id"]),
        )
        log_activity(conn, row["id"], "Inicio de sesión", f"{row['full_name']} ingresó al sistema.")
        conn.commit()

        updated = conn.execute("SELECT * FROM users WHERE id = ?", (row["id"],)).fetchone()

    token = create_access_token(updated["id"], updated["email"], updated["role"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _row_to_public_user(updated),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest):
    """Register a new vendor account and return a JWT token."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    pw_hash = hash_password(payload.password)

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            (payload.email,),
        ).fetchone()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe una cuenta registrada con ese correo electrónico.",
            )

        cur = conn.execute(
            """
            INSERT INTO users (full_name, email, password_hash, role, phone, is_active, last_login, created_at)
            VALUES (?, ?, ?, 'vendedor', ?, 1, ?, ?)
            """,
            (payload.full_name, payload.email, pw_hash, payload.phone or "", now_str, now_str),
        )
        user_id = cur.lastrowid
        log_activity(conn, user_id, "Nuevo registro", f"Nuevo usuario registrado: {payload.full_name}.")
        conn.commit()

        created = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    token = create_access_token(created["id"], created["email"], created["role"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _row_to_public_user(created),
    }


@router.get("/me")
def me(current_user: dict = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return {"user": current_user}


@router.put("/profile")
def update_profile(payload: ProfileUpdateRequest, current_user: dict = Depends(get_current_user)):
    """Update authenticated user's full_name and phone."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE users SET full_name = ?, phone = ? WHERE id = ?",
            (payload.full_name, payload.phone or "", current_user["id"]),
        )
        log_activity(conn, current_user["id"], "Perfil actualizado", f"{payload.full_name} actualizó su perfil.")
        conn.commit()
        updated = conn.execute(
            """
            SELECT id, full_name, email, role, phone, is_active, last_login, created_at
            FROM users WHERE id = ?
            """,
            (current_user["id"],),
        ).fetchone()
    return {"user": _row_to_public_user(updated)}


@router.post("/change-password")
def change_password(payload: ChangePasswordRequest, current_user: dict = Depends(get_current_user)):
    """Verify current password and store a new bcrypt hash."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?",
            (current_user["id"],),
        ).fetchone()
        if row is None or not verify_password(payload.current_password, row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La contraseña actual no es correcta.",
            )

        new_hash = hash_password(payload.new_password)
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (new_hash, current_user["id"]),
        )
        log_activity(conn, current_user["id"], "Cambio de contraseña", "Contraseña actualizada correctamente.")
        conn.commit()
    return {"message": "Contraseña actualizada exitosamente."}
