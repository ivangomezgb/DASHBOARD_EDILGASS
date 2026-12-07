import random
import sqlite3
from datetime import datetime, timedelta
from typing import Optional

import bcrypt

from backend.config import get_db_path


def get_connection() -> sqlite3.Connection:
    """Open a SQLite connection with Row factory and foreign keys enabled."""
    conn = sqlite3.connect(get_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def log_activity(conn: sqlite3.Connection, user_id: Optional[int], action: str, detail: str) -> None:
    """Insert an audit log entry inside the given SQLite connection."""
    conn.execute(
        """
        INSERT INTO activity_logs (user_id, action, detail, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (user_id, action, detail, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
    )


def _hash_seed_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def init_db() -> None:
    """Initialize SQLite schema and populate realistic EDILGASS seed data if empty."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('admin', 'vendedor')),
                phone TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                last_login TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS customers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                zone TEXT NOT NULL,
                customer_type TEXT NOT NULL CHECK (customer_type IN ('Residencial', 'Comercial', 'Industrial')),
                status TEXT NOT NULL CHECK (status IN ('Activo', 'Inactivo')) DEFAULT 'Activo',
                accessibility_needs TEXT NOT NULL DEFAULT 'Ninguna',
                preferred_contact TEXT NOT NULL DEFAULT 'Teléfono',
                priority_delivery INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_accessibility_prefs (
                user_id INTEGER PRIMARY KEY,
                font_scale INTEGER NOT NULL DEFAULT 100,
                high_contrast INTEGER NOT NULL DEFAULT 0,
                dyslexia_font INTEGER NOT NULL DEFAULT 0,
                reduced_motion INTEGER NOT NULL DEFAULT 0,
                color_blind_mode TEXT NOT NULL DEFAULT 'none',
                focus_highlight INTEGER NOT NULL DEFAULT 1,
                line_spacing TEXT NOT NULL DEFAULT 'normal',
                screen_reader_announcements INTEGER NOT NULL DEFAULT 1,
                voice_reading INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                category TEXT NOT NULL CHECK (category IN ('Cilindros GLP', 'Recargas', 'Accesorios', 'Servicios')),
                description TEXT DEFAULT '',
                unit_price REAL NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                min_stock INTEGER NOT NULL DEFAULT 5,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_number TEXT NOT NULL UNIQUE,
                customer_id INTEGER NOT NULL,
                seller_id INTEGER NOT NULL,
                subtotal REAL NOT NULL,
                tax REAL NOT NULL DEFAULT 0,
                total REAL NOT NULL,
                payment_method TEXT NOT NULL CHECK (payment_method IN ('Efectivo', 'Transferencia', 'Tarjeta', 'Crédito')),
                status TEXT NOT NULL CHECK (status IN ('Completada', 'Pendiente', 'En Ruta', 'Cancelada')),
                delivery_address TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (customer_id) REFERENCES customers(id),
                FOREIGN KEY (seller_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS sale_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                line_total REAL NOT NULL,
                FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id)
            );

            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                action TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            );
            """
        )
        # Idempotent migration for existing databases missing inclusion columns on customers
        existing_cols = {
            row["name"] for row in conn.execute("PRAGMA table_info(customers)").fetchall()
        }
        if "accessibility_needs" not in existing_cols:
            conn.execute(
                "ALTER TABLE customers ADD COLUMN accessibility_needs TEXT NOT NULL DEFAULT 'Ninguna'"
            )
        if "preferred_contact" not in existing_cols:
            conn.execute(
                "ALTER TABLE customers ADD COLUMN preferred_contact TEXT NOT NULL DEFAULT 'Teléfono'"
            )
        if "priority_delivery" not in existing_cols:
            conn.execute(
                "ALTER TABLE customers ADD COLUMN priority_delivery INTEGER NOT NULL DEFAULT 0"
            )
        conn.commit()

        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count == 0:
            seed_data(conn)


def seed_data(conn: sqlite3.Connection) -> None:
    """Populate realistic initial data for EDILGASS."""
    now = datetime.now()
    rng = random.Random(20260401)

    def ts(days_ago: int, hour: int = 10, minute: int = 0) -> str:
        dt = now - timedelta(days=days_ago)
        dt = dt.replace(hour=hour % 24, minute=minute % 60, second=0, microsecond=0)
        return dt.strftime("%Y-%m-%d %H:%M:%S")

    # 1. Staff Users
    staff = [
        ("Carlos Mendoza", "admin@edilgass.com", _hash_seed_password("Admin123!"), "admin", "+57 300 412 8890", 1, ts(0, 8, 15), ts(120, 9, 0)),
        ("Laura Gómez", "vendedor@edilgass.com", _hash_seed_password("Ventas123!"), "vendedor", "+57 311 540 2219", 1, ts(0, 9, 40), ts(75, 10, 0)),
        ("Andrés Ramírez", "soporte@edilgass.com", _hash_seed_password("Ventas123!"), "vendedor", "+57 315 809 3341", 1, ts(1, 16, 20), ts(12, 11, 30)),
    ]
    conn.executemany(
        """
        INSERT INTO users (full_name, email, password_hash, role, phone, is_active, last_login, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        staff,
    )

    # 2. EDILGASS Products (3 items intentionally below min_stock for alerts)
    products = [
        ("EDG-CIL-10", "Cilindro GLP 10 lb (Portátil)", "Cilindros GLP", "Cilindro compacto ideal para apartamentos y uso doméstico ligero.", 34000.0, 42, 12, 1, ts(110)),
        ("EDG-CIL-20", "Cilindro GLP 20 lb (Hogar)", "Cilindros GLP", "Cilindro estándar residencial de alta rotación.", 62000.0, 64, 15, 1, ts(110)),
        ("EDG-CIL-33", "Cilindro GLP 33 lb (Estándar)", "Cilindros GLP", "Cilindro de capacidad media para hogares y pequeños negocios.", 96000.0, 8, 12, 1, ts(110)),
        ("EDG-CIL-40", "Cilindro GLP 40 lb (Comercial)", "Cilindros GLP", "Cilindro robusto para restaurantes, panaderías y cocinas.", 118000.0, 29, 10, 1, ts(110)),
        ("EDG-CIL-100", "Cilindro GLP 100 lb (Industrial)", "Cilindros GLP", "Cilindro de gran capacidad para industria y calderas.", 285000.0, 4, 8, 1, ts(100)),
        ("EDG-REC-20", "Recarga GLP 20 lb Express", "Recargas", "Recarga certificada con sello de seguridad EDILGASS.", 54000.0, 90, 20, 1, ts(95)),
        ("EDG-REC-GR", "Gas GLP a Granel (por kg)", "Recargas", "Suministro de gas licuado por kilogramo para tanques estacionarios.", 4800.0, 480, 100, 1, ts(90)),
        ("EDG-ACC-REG", "Regulador de Alta Presión", "Accesorios", "Regulador certificado con manómetro de seguridad integrado.", 45000.0, 6, 10, 1, ts(85)),
        ("EDG-ACC-MAN", "Manguera Trenzada Reforzada 2m", "Accesorios", "Manguera flexible anti-fugas con acoples de bronce.", 28000.0, 35, 10, 1, ts(85)),
        ("EDG-SRV-INS", "Instalación y Revisión Técnica", "Servicios", "Servicio certificado de instalación, prueba de estanqueidad y mantenimiento.", 75000.0, 999, 0, 1, ts(80)),
    ]
    conn.executemany(
        """
        INSERT INTO products (sku, name, category, description, unit_price, stock, min_stock, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        products,
    )

    # 3. Customers (24 varied customers, ~9 in last 14 days)
    customers_spec = [
        ("Restaurante El Fogón", "compras@elfogon.co", "+57 310 224 1101", "Cra 15 #42-18", "Norte", "Comercial", "Activo", 1),
        ("María Fernanda López", "mf.lopez@gmail.com", "+57 312 678 9021", "Calle 82 #11-30 Apto 402", "Norte", "Residencial", "Activo", 2),
        ("Panadería La Espiga Dorada", "gerencia@laespiga.co", "+57 318 441 7720", "Av. Caracas #53-12", "Centro", "Comercial", "Activo", 3),
        ("Jorge Iván Castaño", "jorge.castano@hotmail.com", "+57 301 992 1044", "Diag 40 #21-09", "Occidente", "Residencial", "Activo", 4),
        ("Hotel Mirador del Valle", "abastecimiento@miradorvalle.co", "+57 314 778 3312", "Calle 100 #19-45", "Norte", "Comercial", "Activo", 5),
        ("Industrias Metálicas Apex", "logistica@apexmetal.co", "+57 320 512 6609", "Zona Franca Bodega 14", "Occidente", "Industrial", "Activo", 7),
        ("Valentina Morales", "valen.morales@gmail.com", "+57 304 332 8810", "Calle 19 #8-22", "Centro", "Residencial", "Activo", 9),
        ("Asadero Brasa Viva", "pedidos@brasaviva.co", "+57 317 610 5541", "Av. 1 de Mayo #68-15", "Sur", "Comercial", "Activo", 11),
        ("Lucía Pineda Torres", "lucia.pineda@outlook.com", "+57 313 884 1923", "Cra 7 #127-60", "Oriente", "Residencial", "Activo", 13),
        ("Clínica Santa Clara", "mantenimiento@santaclara.org", "+57 316 902 4411", "Calle 45 #14-80", "Centro", "Industrial", "Activo", 19),
        ("Sebastián Vargas", "sebas.vargas@gmail.com", "+57 300 715 2290", "Cra 50 #24-11", "Occidente", "Residencial", "Activo", 24),
        ("Lavandería Express 24h", "contacto@lavanderia24.co", "+57 319 410 8822", "Calle 63 #22-19", "Centro", "Comercial", "Activo", 28),
        ("Camila Andrea Ruiz", "camila.ruiz@yahoo.com", "+57 305 223 7415", "Transv 28 #39-14", "Oriente", "Residencial", "Activo", 33),
        ("Fábrica de Alimentos Sol", "planta@alimentossol.co", "+57 311 890 1234", "Autopista Sur Km 6", "Sur", "Industrial", "Activo", 38),
        ("Diego Alejandro Mejía", "diego.mejia@gmail.com", "+57 302 654 0987", "Calle 140 #9-18", "Norte", "Residencial", "Activo", 42),
        ("Café & Bistro Central", "admin@cafebistro.co", "+57 315 321 6789", "Cra 9 #12-40", "Centro", "Comercial", "Activo", 48),
        ("Paola Andrea Jiménez", "paola.jimenez@gmail.com", "+57 312 119 8843", "Calle 26 Sur #32-10", "Sur", "Residencial", "Activo", 53),
        ("Textiles del Oriente", "operaciones@textilesoriente.co", "+57 318 765 4321", "Parque Industrial El Rosal", "Oriente", "Industrial", "Activo", 59),
        ("Héctor Fabio Quintero", "hector.quintero@hotmail.com", "+57 301 555 2198", "Calle 72 #10-34", "Norte", "Residencial", "Inactivo", 64),
        ("Pizzería Napoli", "compras@napoli.co", "+57 314 222 9087", "Cra 13 #85-22", "Norte", "Comercial", "Activo", 70),
        ("Natalia Ospina", "natalia.ospina@gmail.com", "+57 300 444 7120", "Calle 51 #17-08", "Centro", "Residencial", "Activo", 75),
        ("Procesadora Láctea Sur", "insumos@lacteasur.co", "+57 317 998 3102", "Km 3 Vía Sibaté", "Sur", "Industrial", "Activo", 82),
        ("Esteban Correa", "esteban.correa@gmail.com", "+57 313 607 4491", "Av. Boyacá #75-18", "Occidente", "Residencial", "Activo", 90),
        ("Comedor Comunitario Paz", "direccion@comedorpaz.org", "+57 316 301 5580", "Calle 38 Sur #78-12", "Sur", "Comercial", "Activo", 102),
    ]
    inclusion_map = {
        "María Fernanda López": ("Adulto mayor", "Llamada asistida", 1),
        "Jorge Iván Castaño": ("Movilidad reducida", "WhatsApp / Texto", 1),
        "Valentina Morales": ("Discapacidad auditiva", "WhatsApp / Texto", 1),
        "Lucía Pineda Torres": ("Discapacidad visual", "Llamada asistida", 1),
        "Natalia Ospina": ("Lectura fácil", "Correo electrónico", 1),
        "Comedor Comunitario Paz": ("Movilidad reducida", "Llamada asistida", 1),
    }

    conn.executemany(
        """
        INSERT INTO customers (
            full_name, email, phone, address, zone, customer_type, status,
            accessibility_needs, preferred_contact, priority_delivery, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (
                n,
                em,
                ph,
                addr,
                zn,
                ct,
                st,
                inclusion_map.get(n, ("Ninguna", "Teléfono", 0))[0],
                inclusion_map.get(n, ("Ninguna", "Teléfono", 0))[1],
                inclusion_map.get(n, ("Ninguna", "Teléfono", 0))[2],
                ts(d, 10 + (i % 8), (i * 11) % 60),
            )
            for i, (n, em, ph, addr, zn, ct, st, d) in enumerate(customers_spec)
        ],
    )

    product_rows = conn.execute("SELECT id, name, category, unit_price FROM products").fetchall()
    customer_rows = conn.execute("SELECT id, address, customer_type FROM customers").fetchall()
    seller_ids = [1, 2, 3]
    payment_methods = ["Efectivo", "Transferencia", "Tarjeta", "Crédito"]

    # 4. ~46 sales across the last 90 days (plus a few older within 12m)
    day_offsets = [
        0, 0, 1, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14,
        15, 17, 19, 21, 23, 25, 27, 29, 32, 35, 39, 43, 47, 51,
        55, 60, 64, 69, 74, 79, 84, 88, 95, 110, 130, 155, 180, 210, 240, 275,
    ]
    year_str = now.strftime("%Y")

    for idx, days_ago in enumerate(day_offsets, start=1):
        cust = customer_rows[rng.randrange(len(customer_rows))]
        seller_id = seller_ids[idx % len(seller_ids)]
        method = payment_methods[rng.randrange(len(payment_methods))]

        if days_ago <= 1 and idx % 3 == 0:
            sale_status = "En Ruta"
        elif days_ago <= 4 and idx % 5 == 0:
            sale_status = "Pendiente"
        elif idx in (18, 34):
            sale_status = "Cancelada"
        else:
            sale_status = "Completada"

        num_items = 1 + (idx % 3)
        chosen_products = rng.sample(product_rows, k=num_items)

        items_payload = []
        subtotal = 0.0
        for prod in chosen_products:
            if prod["category"] == "Recargas" and "Granel" in prod["name"]:
                qty = rng.randint(15, 60)
            elif cust["customer_type"] == "Industrial":
                qty = rng.randint(2, 6)
            elif cust["customer_type"] == "Comercial":
                qty = rng.randint(1, 4)
            else:
                qty = rng.randint(1, 2)

            line_total = round(prod["unit_price"] * qty, 2)
            subtotal += line_total
            items_payload.append((prod["id"], prod["name"], qty, prod["unit_price"], line_total))

        tax = 0.0
        total = round(subtotal + tax, 2)
        invoice_number = f"EG-{year_str}-{idx:04d}"
        created_at = ts(days_ago, 9 + (idx % 10), (idx * 13) % 60)
        notes = "Entrega programada con verificación de válvula." if idx % 4 == 0 else ""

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
                cust["id"],
                seller_id,
                subtotal,
                tax,
                total,
                method,
                sale_status,
                cust["address"],
                notes,
                created_at,
            ),
        )
        sale_id = cur.lastrowid

        for pid, pname, qty, uprice, ltotal in items_payload:
            conn.execute(
                """
                INSERT INTO sale_items (sale_id, product_id, product_name, quantity, unit_price, line_total)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (sale_id, pid, pname, qty, uprice, ltotal),
            )

    # 5. Initial Activity Logs
    activities = [
        (1, "Sistema inicializado", "Base de datos EDILGASS cargada con inventario y clientes iniciales.", ts(2, 8, 0)),
        (2, "Nueva venta", "Factura EG-{}-0002 registrada para María Fernanda López.".format(year_str), ts(1, 11, 20)),
        (3, "Nuevo cliente", "Restaurante El Fogón registrado en zona Norte.", ts(1, 14, 15)),
        (1, "Alerta de inventario", "Cilindro GLP 33 lb, Cilindro 100 lb y Regulador bajo stock mínimo.", ts(0, 8, 30)),
        (2, "Despacho en ruta", "Pedido reciente marcado En Ruta para entrega inmediata.", ts(0, 10, 5)),
        (1, "Programa Inclusivo EDILGASS", "Módulo de accesibilidad e inclusión activado con 6 clientes prioritarios.", ts(0, 10, 30)),
    ]
    conn.executemany(
        """
        INSERT INTO activity_logs (user_id, action, detail, created_at)
        VALUES (?, ?, ?, ?)
        """,
        activities,
    )
    conn.commit()
