# DASHBOARD_EDILGASS

Sistema integral de gestión comercial, ventas, clientes nuevos, inventario GLP y reportes para **EDILGASS**, construido con **FastAPI + SQLite** en el backend y una interfaz web SaaS moderna con tema oscuro/claro en **HTML / CSS / JavaScript (ES Modules)**.

## Funcionalidades principales

- **Autenticación y Roles (`JWT` + `bcrypt`)**:
  - Inicio de sesión, registro de vendedores, cierre de sesión, edición de perfil y cambio de contraseña.
  - Control de acceso por roles (`admin` y `vendedor`).
- **Dashboard Principal**:
  - Selector de rango temporal (`7 días`, `30 días`, `90 días`, `12 meses`) con comparativa porcentual contra el período anterior.
  - KPIs de Ingresos Totales, Ventas Realizadas, Usuarios/Clientes Nuevos y Ticket Promedio.
  - Gráfica interactiva de evolución de ventas, distribución de métodos de pago, top productos, últimas ventas, clientes nuevos recientes y alertas de stock bajo.
- **Módulo y Detalle de Ventas**:
  - Listado paginado con filtros por búsqueda, estado (`Completada`, `En Ruta`, `Pendiente`, `Cancelada`), método de pago y rango de fechas.
  - Registro de nuevas ventas con múltiples líneas de producto, cálculo automático de subtotal/IVA/total y descuento automático de inventario.
  - Drawer lateral de **Detalle de Venta** con cambio de estado en vivo (restauración automática de stock si se cancela) e impresión de comprobante.
- **Clientes, Usuarios Nuevos y Equipo**:
  - Seguimiento de altas recientes (`últimos 7 días` / `30 días`), segmentación (`Residencial`, `Comercial`, `Industrial`), creación/edición y total de compras.
  - Gestión de usuarios del equipo (`admin` / `vendedor`) con activación y cambio de rol para administradores.
- **Inventario GLP**:
  - Catálogo de cilindros, recargas, accesorios y servicios con alertas visuales de stock mínimo, ajuste rápido de stock y creación/edición para administradores.
- **Reportes y Exportación CSV**:
  - Ranking de vendedores, ventas por zona e ingresos por categoría, más descarga directa en CSV (`edilgass_ventas.csv`, `edilgass_clientes.csv`, `edilgass_inventario.csv`) e impresión.
- **Accesibilidad e Inclusión (WCAG 2.1)**:
  - Panel rápido accesible desde Login y Topbar (`Alt + A`) y vista dedicada **Accesibilidad e Inclusión**.
  - Escalado tipográfico (`90%–140%`), **Alto Contraste (WCAG AAA)**, tipografía de lectura fácil / dislexia, espaciado de líneas, reducción de animaciones, filtros para daltonismo (Protanopía, Deuteranopía, Tritanopía, Escala de grises), foco visible reforzado, skip-link, anuncios `aria-live` y lectura en voz alta (`SpeechSynthesis`).
  - Programa de **Atención Prioritaria e Inclusiva** para clientes (necesidades de apoyo, canal preferido y entrega prioritaria reflejada en el detalle de ventas).
  - Atajos de teclado: `Alt + A` (accesibilidad rápida), `Alt + 1..6` (navegación entre vistas), `Esc` (cerrar modales/drawers).

## Instalación y ejecución

1. Activar el entorno virtual e instalar dependencias (si aún no está creado):

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

2. Iniciar el servidor:

```powershell
.venv\Scripts\python main.py
```

3. Abrir en el navegador:
   - Aplicación web: `http://127.0.0.1:8000/`
   - Documentación Swagger API: `http://127.0.0.1:8000/docs`

## Credenciales demo precargadas

| Rol | Correo | Contraseña |
|---|---|---|
| Administrador | `admin@edilgass.com` | `Admin123!` |
| Vendedor | `vendedor@edilgass.com` | `Ventas123!` |
| Vendedor / Soporte | `soporte@edilgass.com` | `Ventas123!` |

## Endpoints principales de la API

- `GET /api/health` — Estado del servicio
- `POST /api/auth/login`, `POST /api/auth/register`, `GET /api/auth/me`, `PUT /api/auth/profile`, `POST /api/auth/change-password`
- `GET /api/dashboard/summary?range=30d`
- `GET /api/sales`, `GET /api/sales/{id}`, `POST /api/sales`, `PATCH /api/sales/{id}/status`, `DELETE /api/sales/{id}`
- `GET /api/customers`, `POST /api/customers`, `PUT /api/customers/{id}`, `DELETE /api/customers/{id}`
- `GET /api/users`, `POST /api/users`, `PATCH /api/users/{id}`
- `GET /api/products`, `POST /api/products`, `PUT /api/products/{id}`, `PATCH /api/products/{id}/stock`, `DELETE /api/products/{id}`
- `GET /api/reports/overview`, `GET /api/reports/export/sales.csv`, `GET /api/reports/export/customers.csv`, `GET /api/reports/export/inventory.csv`
- `GET /api/accessibility/preferences`, `PUT /api/accessibility/preferences`, `POST /api/accessibility/preferences/reset`, `GET /api/accessibility/inclusion/summary`

## Pruebas automatizadas

```powershell
.venv\Scripts\pytest -v
```
