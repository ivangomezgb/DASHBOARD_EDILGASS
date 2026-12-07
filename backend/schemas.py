import re
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not EMAIL_REGEX.match(cleaned):
        raise ValueError("Correo electrónico inválido")
    return cleaned


# --- Auth & Profile ---
class LoginRequest(BaseModel):
    email: str
    password: str = Field(..., min_length=1)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str
    password: str = Field(..., min_length=6, max_length=100)
    phone: Optional[str] = Field(default="", max_length=30)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    phone: Optional[str] = Field(default="", max_length=30)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6, max_length=100)


# --- Staff Users ---
class UserCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: str
    password: str = Field(..., min_length=6, max_length=100)
    role: Literal["admin", "vendedor"] = "vendedor"
    phone: Optional[str] = Field(default="", max_length=30)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    phone: Optional[str] = Field(default=None, max_length=30)
    role: Optional[Literal["admin", "vendedor"]] = None
    is_active: Optional[bool] = None


# --- Customers ---
class CustomerCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str
    phone: str = Field(..., min_length=5, max_length=30)
    address: str = Field(..., min_length=3, max_length=200)
    zone: str = Field(default="Centro", min_length=2, max_length=60)
    customer_type: Literal["Residencial", "Comercial", "Industrial"] = "Residencial"
    status: Literal["Activo", "Inactivo"] = "Activo"
    accessibility_needs: Optional[str] = Field(default="Ninguna", max_length=120)
    preferred_contact: Optional[str] = Field(default="Teléfono", max_length=60)
    priority_delivery: Optional[bool] = False

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[str] = None
    phone: Optional[str] = Field(default=None, min_length=5, max_length=30)
    address: Optional[str] = Field(default=None, min_length=3, max_length=200)
    zone: Optional[str] = Field(default=None, min_length=2, max_length=60)
    customer_type: Optional[Literal["Residencial", "Comercial", "Industrial"]] = None
    status: Optional[Literal["Activo", "Inactivo"]] = None
    accessibility_needs: Optional[str] = Field(default=None, max_length=120)
    preferred_contact: Optional[str] = Field(default=None, max_length=60)
    priority_delivery: Optional[bool] = None

    @field_validator("email")
    @classmethod
    def check_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _validate_email(v)


# --- Products ---
class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=120)
    category: Literal["Cilindros GLP", "Recargas", "Accesorios", "Servicios"]
    description: Optional[str] = Field(default="", max_length=300)
    unit_price: float = Field(..., gt=0)
    stock: int = Field(default=0, ge=0)
    min_stock: int = Field(default=5, ge=0)


class ProductUpdate(BaseModel):
    sku: Optional[str] = Field(default=None, min_length=2, max_length=40)
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    category: Optional[Literal["Cilindros GLP", "Recargas", "Accesorios", "Servicios"]] = None
    description: Optional[str] = Field(default=None, max_length=300)
    unit_price: Optional[float] = Field(default=None, gt=0)
    stock: Optional[int] = Field(default=None, ge=0)
    min_stock: Optional[int] = Field(default=None, ge=0)
    is_active: Optional[bool] = None


class StockAdjustRequest(BaseModel):
    delta: Optional[int] = None
    set_stock: Optional[int] = Field(default=None, ge=0)


# --- Sales ---
class SaleItemCreate(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0, le=10000)


class SaleCreate(BaseModel):
    customer_id: int = Field(..., gt=0)
    payment_method: Literal["Efectivo", "Transferencia", "Tarjeta", "Crédito"] = "Efectivo"
    status: Literal["Completada", "Pendiente", "En Ruta", "Cancelada"] = "Completada"
    delivery_address: Optional[str] = Field(default="", max_length=220)
    notes: Optional[str] = Field(default="", max_length=400)
    tax_rate: float = Field(default=0.0, ge=0.0, le=0.5)
    items: list[SaleItemCreate] = Field(..., min_length=1)


class SaleStatusUpdate(BaseModel):
    status: Literal["Completada", "Pendiente", "En Ruta", "Cancelada"]


# --- Accessibility & Inclusion ---
class AccessibilityPrefsUpdate(BaseModel):
    font_scale: int = Field(default=100, ge=90, le=140)
    high_contrast: bool = False
    dyslexia_font: bool = False
    reduced_motion: bool = False
    color_blind_mode: Literal["none", "protanopia", "deuteranopia", "tritanopia", "grayscale"] = "none"
    focus_highlight: bool = True
    line_spacing: Literal["normal", "comfortable", "wide"] = "normal"
    screen_reader_announcements: bool = True
    voice_reading: bool = False
