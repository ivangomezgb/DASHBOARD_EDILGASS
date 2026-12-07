from datetime import timedelta
import random

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.core.models import ActivityLog
from apps.customers.models import Customer
from apps.inventory.models import Product
from apps.sales.models import Sale, SaleItem


@transaction.atomic
def seed_database() -> bool:
    """Populate realistic EDILGASS seed data if no users exist yet. Returns True if seeded."""
    if User.objects.exists():
        return False

    now = timezone.localtime(timezone.now())
    rng = random.Random(20260401)

    def ts(days_ago: int, hour: int = 10, minute: int = 0):
        dt = now - timedelta(days=days_ago)
        return dt.replace(hour=hour % 24, minute=minute % 60, second=0, microsecond=0)

    # 1. Staff Users
    admin_user = User.objects.create_superuser(
        email="admin@edilgass.com",
        password="Admin123!",
        full_name="Carlos Mendoza",
        phone="+57 300 412 8890",
        last_login=ts(0, 8, 15),
        created_at=ts(120, 9, 0),
    )
    seller_user = User.objects.create_user(
        email="vendedor@edilgass.com",
        password="Ventas123!",
        full_name="Laura Gómez",
        role="vendedor",
        phone="+57 311 540 2219",
        last_login=ts(0, 9, 40),
        created_at=ts(75, 10, 0),
    )
    support_user = User.objects.create_user(
        email="soporte@edilgass.com",
        password="Ventas123!",
        full_name="Andrés Ramírez",
        role="vendedor",
        phone="+57 315 809 3341",
        last_login=ts(1, 16, 20),
        created_at=ts(12, 11, 30),
    )
    sellers = [admin_user, seller_user, support_user]

    # 2. EDILGASS Products (3 items intentionally below min_stock)
    products_spec = [
        ("EDG-CIL-10", "Cilindro GLP 10 lb (Portátil)", "Cilindros GLP", "Cilindro compacto ideal para apartamentos y uso doméstico ligero.", 34000.0, 42, 12, 110),
        ("EDG-CIL-20", "Cilindro GLP 20 lb (Hogar)", "Cilindros GLP", "Cilindro estándar residencial de alta rotación.", 62000.0, 64, 15, 110),
        ("EDG-CIL-33", "Cilindro GLP 33 lb (Estándar)", "Cilindros GLP", "Cilindro de capacidad media para hogares y pequeños negocios.", 96000.0, 8, 12, 110),
        ("EDG-CIL-40", "Cilindro GLP 40 lb (Comercial)", "Cilindros GLP", "Cilindro robusto para restaurantes, panaderías y cocinas.", 118000.0, 29, 10, 110),
        ("EDG-CIL-100", "Cilindro GLP 100 lb (Industrial)", "Cilindros GLP", "Cilindro de gran capacidad para industria y calderas.", 285000.0, 4, 8, 100),
        ("EDG-REC-20", "Recarga GLP 20 lb Express", "Recargas", "Recarga certificada con sello de seguridad EDILGASS.", 54000.0, 90, 20, 95),
        ("EDG-REC-GR", "Gas GLP a Granel (por kg)", "Recargas", "Suministro de gas licuado por kilogramo para tanques estacionarios.", 4800.0, 480, 100, 90),
        ("EDG-ACC-REG", "Regulador de Alta Presión", "Accesorios", "Regulador certificado con manómetro de seguridad integrado.", 45000.0, 6, 10, 85),
        ("EDG-ACC-MAN", "Manguera Trenzada Reforzada 2m", "Accesorios", "Manguera flexible anti-fugas con acoples de bronce.", 28000.0, 35, 10, 85),
        ("EDG-SRV-INS", "Instalación y Revisión Técnica", "Servicios", "Servicio certificado de instalación, prueba de estanqueidad y mantenimiento.", 75000.0, 999, 0, 80),
    ]
    products = [
        Product.objects.create(
            sku=sku,
            name=name,
            category=cat,
            description=desc,
            unit_price=price,
            stock=stock,
            min_stock=min_stock,
            is_active=True,
            created_at=ts(days),
        )
        for sku, name, cat, desc, price, stock, min_stock, days in products_spec
    ]

    # 3. Customers (24 varied, 6 with inclusive priority delivery)
    inclusion_map = {
        "María Fernanda López": ("Adulto mayor", "Llamada asistida", True),
        "Jorge Iván Castaño": ("Movilidad reducida", "WhatsApp / Texto", True),
        "Valentina Morales": ("Discapacidad auditiva", "WhatsApp / Texto", True),
        "Lucía Pineda Torres": ("Discapacidad visual", "Llamada asistida", True),
        "Natalia Ospina": ("Lectura fácil", "Correo electrónico", True),
        "Comedor Comunitario Paz": ("Movilidad reducida", "Llamada asistida", True),
    }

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

    customers = []
    for idx, (n, em, ph, addr, zn, ct, st, d) in enumerate(customers_spec):
        needs, contact, prio = inclusion_map.get(n, ("Ninguna", "Teléfono", False))
        customers.append(
            Customer.objects.create(
                full_name=n,
                email=em,
                phone=ph,
                address=addr,
                zone=zn,
                customer_type=ct,
                status=st,
                accessibility_needs=needs,
                preferred_contact=contact,
                priority_delivery=prio,
                created_at=ts(d, 10 + (idx % 8), (idx * 11) % 60),
            )
        )

    # 4. ~46 Sales
    payment_methods = ["Efectivo", "Transferencia", "Tarjeta", "Crédito"]
    day_offsets = [
        0, 0, 1, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14,
        15, 17, 19, 21, 23, 25, 27, 29, 32, 35, 39, 43, 47, 51,
        55, 60, 64, 69, 74, 79, 84, 88, 95, 110, 130, 155, 180, 210, 240, 275,
    ]
    year_str = now.strftime("%Y")

    for idx, days_ago in enumerate(day_offsets, start=1):
        cust = customers[rng.randrange(len(customers))]
        seller = sellers[idx % len(sellers)]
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
        chosen_products = rng.sample(products, k=num_items)

        items_payload = []
        subtotal = 0.0
        for prod in chosen_products:
            if prod.category == "Recargas" and "Granel" in prod.name:
                qty = rng.randint(15, 60)
            elif cust.customer_type == "Industrial":
                qty = rng.randint(2, 6)
            elif cust.customer_type == "Comercial":
                qty = rng.randint(1, 4)
            else:
                qty = rng.randint(1, 2)

            line_total = round(prod.unit_price * qty, 2)
            subtotal += line_total
            items_payload.append((prod, qty, line_total))

        total = round(subtotal, 2)
        sale = Sale.objects.create(
            invoice_number=f"EG-{year_str}-{idx:04d}",
            customer=cust,
            seller=seller,
            subtotal=subtotal,
            tax=0.0,
            total=total,
            payment_method=method,
            status=sale_status,
            delivery_address=cust.address,
            notes="Entrega programada con verificación de válvula." if idx % 4 == 0 else "",
            created_at=ts(days_ago, 9 + (idx % 10), (idx * 13) % 60),
        )
        SaleItem.objects.bulk_create(
            [
                SaleItem(
                    sale=sale,
                    product=prod,
                    product_name=prod.name,
                    quantity=qty,
                    unit_price=prod.unit_price,
                    line_total=ltotal,
                )
                for prod, qty, ltotal in items_payload
            ]
        )

    # 5. Initial Activity Logs
    ActivityLog.objects.bulk_create(
        [
            ActivityLog(user=admin_user, action="Sistema inicializado", detail="Base de datos Django EDILGASS cargada con inventario y clientes.", created_at=ts(2, 8, 0)),
            ActivityLog(user=seller_user, action="Nueva venta", detail=f"Factura EG-{year_str}-0002 registrada para María Fernanda López.", created_at=ts(1, 11, 20)),
            ActivityLog(user=support_user, action="Nuevo cliente", detail="Restaurante El Fogón registrado en zona Norte.", created_at=ts(1, 14, 15)),
            ActivityLog(user=admin_user, action="Alerta de inventario", detail="Cilindro GLP 33 lb, Cilindro 100 lb y Regulador bajo stock mínimo.", created_at=ts(0, 8, 30)),
            ActivityLog(user=seller_user, action="Despacho en ruta", detail="Pedido reciente marcado En Ruta para entrega inmediata.", created_at=ts(0, 10, 5)),
            ActivityLog(user=admin_user, action="Programa Inclusivo EDILGASS", detail="Módulo de accesibilidad e inclusión activado con 6 clientes prioritarios.", created_at=ts(0, 10, 30)),
        ]
    )
    return True


class Command(BaseCommand):
    help = "Carga los datos iniciales de demostración de EDILGASS (idempotente)."

    def handle(self, *args, **options):
        seeded = seed_database()
        if seeded:
            self.stdout.write(self.style.SUCCESS("Datos iniciales de EDILGASS cargados correctamente."))
        else:
            self.stdout.write("La base de datos ya contiene usuarios; no se realizaron cambios.")
