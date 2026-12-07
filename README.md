# DASHBOARD_EDILGASS (Django + DRF Modular)

Sistema integral de gestión comercial, ventas, clientes nuevos, inventario GLP, reportes y accesibilidad para **EDILGASS**, construido con **Django 5.2 + Django REST Framework + SimpleJWT** bajo una arquitectura modular escalable, y una interfaz web SaaS moderna oscuro/claro en **HTML / CSS / JavaScript (ES Modules)**.

## Arquitectura Modular

```text
dashboard_edil/
├── manage.py                    # CLI estándar de Django
├── main.py                      # Lanzador rápido (migrate + seed_edilgass + runserver)
├── config/                      # Configuración global (settings, urls, wsgi, asgi)
├── apps/
│   ├── core/                    # Base compartida: TimeStampedModel, permisos, ActivityLog, seed_edilgass, api_urls
│   ├── accounts/                # Usuario personalizado (email + rol), JWT auth y gestión de staff
│   ├── customers/               # Clientes, usuarios nuevos y atención prioritaria/inclusión
│   ├── inventory/               # Catálogo GLP, stock mínimo y ajustes de inventario
│   ├── sales/                   # Ventas, ítems y capa services.py transaccional (@transaction.atomic)
│   ├── reports/                 # Dashboard KPIs/series, analítica y exportación CSV UTF-8 BOM
│   └── accessibility/           # Preferencias WCAG 2.1 por usuario y resumen de inclusión
├── static/                      # Frontend SaaS offline-ready (ES Modules + Canvas/SVG)
└── tests/                       # Suite automatizada pytest-django + DRF APIClient
```

## Funcionalidades principales

- **Autenticación JWT y Roles (`admin` / `vendedor`)**: Login, registro, perfil, cambio de contraseña y Django Admin nativo (`/admin/`).
- **Dashboard Principal**: Selector de rango (`7d`, `30d`, `90d`, `12m`), KPIs comparativos, gráfica de evolución de ventas, métodos de pago, top productos, clientes nuevos recientes y alertas de stock bajo.
- **Ventas y Detalle de Facturas**: Filtros avanzados, paginación, creación multi-producto con descuento automático de stock, drawer de detalle con cambio de estado (restaurando stock al cancelar) e impresión de comprobante.
- **Clientes, Usuarios Nuevos y Equipo**: Segmentación (`Residencial`, `Comercial`, `Industrial`), filtro por altas recientes (`7d` / `30d`), entrega prioritaria e historial de compras.
- **Inventario GLP y Reportes CSV**: Ajuste rápido de stock, ranking de vendedores, ventas por zona y descarga CSV (`sales.csv`, `customers.csv`, `inventory.csv`).
- **Accesibilidad e Inclusión (WCAG 2.1)**: Escalado `90%–140%`, Alto Contraste AAA, tipografía lectura fácil/dislexia, espaciado de líneas, filtros de daltonismo, reducción de movimiento, foco visible, `skip-link`, `aria-live`, lectura por voz y atajos (`Alt + A`, `Alt + 1..6`, `Esc`).

## Instalación y ejecución

1. Instalar dependencias (si aún no está creado el entorno `.venv`):

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

2. Ejecutar el proyecto (opción rápida — aplica migraciones, carga datos demo si la BD está vacía e inicia el servidor):

```powershell
.venv\Scripts\python main.py
```

O usando los comandos estándar de Django:

```powershell
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py seed_edilgass
.venv\Scripts\python manage.py runserver 127.0.0.1:8000
```

3. Abrir en el navegador:
   - **Dashboard EDILGASS:** `http://127.0.0.1:8000/`
   - **Panel Django Admin:** `http://127.0.0.1:8000/admin/`

## Credenciales demo precargadas

| Rol | Correo | Contraseña |
|---|---|---|
| Administrador (Superuser) | `admin@edilgass.com` | `Admin123!` |
| Vendedor | `vendedor@edilgass.com` | `Ventas123!` |
| Vendedor / Soporte | `soporte@edilgass.com` | `Ventas123!` |

## Cómo escalar y agregar un nuevo módulo en 3 pasos

Por ejemplo, para agregar un módulo de **Rutas y Repartidores** (`apps/deliveries`):

1. **Crear la app en `apps/deliveries/`**: define tus modelos heredando de `TimeStampedModel` (`apps/core/models.py`), `serializers.py`, `services.py` (con `@transaction.atomic`), `views.py`, `urls.py` y `admin.py`.
2. **Registrarla**: añade `"apps.deliveries"` en `INSTALLED_APPS` dentro de [config/settings.py](config/settings.py) y monta su router en [apps/core/api_urls.py](apps/core/api_urls.py):
   ```python
   path("deliveries/", include("apps.deliveries.urls")),
   ```
3. **Migrar y probar**:
   ```powershell
   .venv\Scripts\python manage.py makemigrations deliveries
   .venv\Scripts\python manage.py migrate
   .venv\Scripts\pytest -v
   ```

## Pasar de SQLite a PostgreSQL

Copia `.env.example` a `.env`, ajusta `DATABASE_ENGINE=postgres` con tus credenciales (`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`), instala `psycopg[binary]` y ejecuta `.venv\Scripts\python manage.py migrate`.

## Pruebas automatizadas

```powershell
.venv\Scripts\pytest -v
```
