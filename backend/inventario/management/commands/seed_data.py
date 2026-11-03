import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from inventario.models import (
    Categoria,
    KitDetalle,
    KitProcedimiento,
    Lote,
    MovimientoInventario,
    OrdenCompra,
    PerfilUsuario,
    Producto,
    Proveedor,
    Ubicacion,
)

User = get_user_model()


class Command(BaseCommand):
    help = 'Limpia la BD y la puebla con datos masivos de prueba para Dashboard y BI'

    # ------------------------------------------------------------------ #
    # Utilidades
    # ------------------------------------------------------------------ #
    def _limpiar(self):
        self.stdout.write("Limpiando datos previos...")
        MovimientoInventario.objects.all().delete()
        KitDetalle.objects.all().delete()
        KitProcedimiento.objects.all().delete()
        Lote.objects.all().delete()
        OrdenCompra.objects.all().delete()
        Producto.objects.all().delete()
        Proveedor.objects.all().delete()
        Categoria.objects.all().delete()
        Ubicacion.objects.all().delete()

    def _perfil(self):
        """Devuelve un PerfilUsuario para asociar movimientos y órdenes."""
        user = User.objects.filter(is_superuser=True).first() or User.objects.first()
        if not user:
            user = User.objects.create_superuser(
                username='admin', email='admin@clinica.local', password='admin123'
            )
        perfil, _ = PerfilUsuario.objects.get_or_create(
            user=user, defaults={'rol': 'ADMINISTRADOR'}
        )
        return perfil

    # ------------------------------------------------------------------ #
    # Handle
    # ------------------------------------------------------------------ #
    @transaction.atomic
    def handle(self, *args, **kwargs):
        random.seed(42)
        self._limpiar()
        self.stdout.write("Poblando base de datos con datos masivos...")

        hoy = timezone.now().date()
        perfil = self._perfil()

        # -------------------------------------------------------------- #
        # 1. Categorías
        # -------------------------------------------------------------- #
        nombres_categorias = [
            "Anestesia y Quirúrgicos",
            "Restauración y Estética",
            "Protección e Higiene",
            "Endodoncia",
            "Ortodoncia",
            "Periodoncia",
            "Implantología",
            "Radiología e Imágenes",
            "Prótesis y Laboratorio",
            "Descartables Generales",
        ]
        categorias = [Categoria.objects.create(nombre=n) for n in nombres_categorias]

        # -------------------------------------------------------------- #
        # 2. Ubicaciones
        # -------------------------------------------------------------- #
        nombres_ubicaciones = [
            "Bodega Central",
            "Box 1",
            "Box 2 Maró Kids",
            "Box 3 Ortodoncia",
            "Box 4 Endodoncia",
            "Recepción",
        ]
        ubicaciones = [Ubicacion.objects.create(nombre=n) for n in nombres_ubicaciones]

        # -------------------------------------------------------------- #
        # 3. Proveedores
        # -------------------------------------------------------------- #
        proveedores_data = [
            ("Dental Supply SpA", "76.111.222-3", "Dental Supply"),
            ("Dentaltécnica Ltda", "77.222.333-4", "Dentaltécnica"),
            ("Insumos Odontológicos Chile", "78.333.444-5", "Insumos Odonto"),
            ("MediDent Distribuciones", "79.444.555-6", "MediDent"),
            ("BioMateriales Andinos", "80.555.666-7", "BioAndes"),
            ("Ortodoncia Express", "81.666.777-8", "OrtoExpress"),
            ("Endo Solutions", "82.777.888-9", "EndoSolutions"),
            ("Global Dental Import", "83.888.999-0", "GlobalDental"),
        ]
        proveedores = []
        for nombre, rut, fantasia in proveedores_data:
            proveedores.append(Proveedor.objects.create(
                nombre_fantasia=fantasia,
                rut_empresa=rut,
                contacto_nombre=nombre,
                email=f"contacto@{fantasia.lower().replace(' ', '')}.cl",
                telefono=f"+56 2 {random.randint(20000000, 29999999)}",
            ))

        # -------------------------------------------------------------- #
        # 4. Productos (60)
        # -------------------------------------------------------------- #
        catalogo = {
            "Anestesia y Quirúrgicos": [
                ("Lidocaína 2% con Epinefrina", "caja", 20),
                ("Mepivacaína 3% sin Vasoconstrictor", "caja", 15),
                ("Agujas Cortas 30G (Caja 100u)", "caja", 15),
                ("Agujas Largas 27G (Caja 100u)", "caja", 15),
                ("Sutura Seda 3-0", "unidad", 10),
                ("Sutura Nylon 4-0", "unidad", 10),
                ("Bisturí Hoja 15", "caja", 8),
                ("Gasas Estériles 10x10", "caja", 30),
            ],
            "Restauración y Estética": [
                ("Resina Compuesta A2 Filtek", "cartucho", 10),
                ("Resina Compuesta A3 Filtek", "cartucho", 10),
                ("Resina Flow A2", "cartucho", 8),
                ("Ácido Grabador 37%", "frasco", 6),
                ("Adhesivo Universal", "frasco", 6),
                ("Tiras de Pulir", "caja", 5),
                ("Piedra Pómez", "frasco", 4),
                ("Blanqueador 16%", "kit", 5),
            ],
            "Protección e Higiene": [
                ("Guantes de Nitrilo Talla M (Caja 100u)", "caja", 50),
                ("Guantes de Nitrilo Talla L (Caja 100u)", "caja", 50),
                ("Mascarillas Quirúrgicas (Caja 50u)", "caja", 40),
                ("Pechera Descartable (Pack 100u)", "caja", 30),
                ("Gorro Descartable (Caja 100u)", "caja", 25),
                ("Alcohol 70% 1L", "frasco", 20),
                ("Clorhexidina 2% 1L", "frasco", 15),
            ],
            "Endodoncia": [
                ("Limas K-Flex 15-40", "kit", 8),
                ("Limas Rotatorias ProTaper", "kit", 6),
                ("Conos de Gutapercha", "caja", 10),
                ("Cemento Sellador Endo", "frasco", 5),
                ("Hipoclorito de Sodio 5%", "frasco", 10),
                ("Papel Absorbente Endo", "caja", 8),
            ],
            "Ortodoncia": [
                ("Brackets Metálicos (Kit 20u)", "kit", 10),
                ("Brackets Cerámicos (Kit 20u)", "kit", 8),
                ("Arco NiTi 0.014", "unidad", 20),
                ("Arco NiTi 0.016", "unidad", 20),
                ("Elásticos de Cadena", "caja", 15),
                ("Ligaduras Metálicas", "caja", 15),
                ("Tubos Molares", "caja", 10),
            ],
            "Periodoncia": [
                ("Curetas Gracey", "kit", 5),
                ("Sonda Periodontal", "unidad", 6),
                ("Hilo de Sutura Periodontal", "unidad", 10),
                ("Gel Antibacteriano Perio", "frasco", 8),
            ],
            "Implantología": [
                ("Implante Titanio 4.0x10mm", "unidad", 5),
                ("Implante Titanio 4.5x12mm", "unidad", 5),
                ("Pilar Hexagonal", "unidad", 8),
                ("Kit Fresas Implante", "kit", 3),
                ("Membrana Colágeno", "unidad", 6),
            ],
            "Radiología e Imágenes": [
                ("Película Radiográfica Periapical", "caja", 10),
                ("Revelador Radiográfico", "frasco", 5),
                ("Fijador Radiográfico", "frasco", 5),
                ("Fundas Sensor Intraoral", "caja", 8),
            ],
            "Prótesis y Laboratorio": [
                ("Yeso Piedra Tipo IV", "caja", 10),
                ("Yeso Tipo III", "caja", 10),
                ("Acrílico Base Prótesis", "frasco", 6),
                ("Cera Rosa Laboratorio", "caja", 5),
                ("Separador Yeso", "frasco", 4),
            ],
            "Descartables Generales": [
                ("Vasos Descartables (Pack 100u)", "caja", 20),
                ("Eyector Saliva (Pack 100u)", "caja", 20),
                ("Rollos Algodón (Pack 100u)", "caja", 15),
                ("Servilletas Descartables", "caja", 15),
                ("Bolsas Esterilización", "caja", 12),
            ],
        }

        productos = []
        codigo = 7891000
        for cat_nombre, items in catalogo.items():
            cat = next(c for c in categorias if c.nombre == cat_nombre)
            for nombre, unidad, stock_min in items:
                codigo += 1
                productos.append(Producto.objects.create(
                    codigo_barras=str(codigo),
                    nombre=nombre,
                    categoria=cat,
                    proveedor_habitual=random.choice(proveedores),
                    unidad_medida=unidad,
                    stock_minimo=stock_min,
                    activo=True,
                ))

        # -------------------------------------------------------------- #
        # 5. Lotes (varios por producto, con fechas variadas)
        # -------------------------------------------------------------- #
        lotes = []
        contador_lote = 0
        for prod in productos:
            n_lotes = random.randint(1, 4)
            for _ in range(n_lotes):
                contador_lote += 1
                r = random.random()
                if r < 0.10:
                    dias_venc = random.randint(-180, -1)   # vencido
                elif r < 0.25:
                    dias_venc = random.randint(1, 30)      # por vencer
                else:
                    dias_venc = random.randint(60, 730)    # vigente

                dias_compra = random.randint(30, 400)
                # Garantizar que la cantidad inicial cubra al menos el stock mínimo
                cant_inicial = max(
                    prod.stock_minimo,
                    random.choice([10, 20, 30, 50, 80, 100, 150, 200]),
                )
                if random.random() < 0.15:
                    cant_actual = random.randint(0, max(1, prod.stock_minimo // 2))
                else:
                    cant_actual = random.randint(prod.stock_minimo, cant_inicial)

                lote = Lote.objects.create(
                    numero_lote=f"LOT-{hoy.year}-{contador_lote:05d}",
                    producto=prod,
                    cantidad_inicial=cant_inicial,
                    cantidad_actual=cant_actual,
                    fecha_compra=hoy - timedelta(days=dias_compra),
                    fecha_vencimiento=hoy + timedelta(days=dias_venc),
                    costo_unitario=Decimal(random.randint(500, 150000)),
                )
                lotes.append(lote)

        # -------------------------------------------------------------- #
        # 6. Movimientos (últimos 12 meses, ~800 registros)
        # -------------------------------------------------------------- #
        tipos = [
            ('ENTRADA', 0.30),
            ('CONSUMO', 0.45),
            ('TRASLADO', 0.10),
            ('MERMA_PERDIDA', 0.05),
            ('MERMA_VENCIMIENTO', 0.05),
            ('AJUSTE', 0.05),
        ]
        tipos_pool = [t for t, w in tipos for _ in range(int(w * 100))]

        movimientos = []
        for _ in range(800):
            lote = random.choice(lotes)
            tipo = random.choice(tipos_pool)
            cantidad = random.randint(1, max(1, min(20, lote.cantidad_inicial)))
            ubic_origen = random.choice(ubicaciones)
            ubic_destino = random.choice(ubicaciones)

            movimientos.append(MovimientoInventario(
                lote=lote,
                tipo_movimiento=tipo,
                cantidad=cantidad,
                origen=ubic_origen,
                destino=ubic_destino if tipo == 'TRASLADO' else None,
                usuario=perfil,
                motivo_perdida=(
                    f"Movimiento de prueba {tipo.lower()}"
                    if tipo in ('MERMA_PERDIDA', 'MERMA_VENCIMIENTO', 'AJUSTE')
                    else None
                ),
            ))
        MovimientoInventario.objects.bulk_create(movimientos)

        # fecha_hora es auto_now_add: se sobrescribe con update() para
        # distribuir los movimientos en los últimos 12 meses.
        for mov in MovimientoInventario.objects.all():
            dias_atras = random.randint(0, 365)
            fecha = timezone.now() - timedelta(
                days=dias_atras,
                hours=random.randint(0, 23),
                minutes=random.randint(0, 59),
            )
            MovimientoInventario.objects.filter(pk=mov.pk).update(fecha_hora=fecha)

        # -------------------------------------------------------------- #
        # 7. Órdenes de compra (25 en distintos estados)
        # -------------------------------------------------------------- #
        estados = ['borrador', 'enviada', 'recibida', 'cancelada']
        for _ in range(25):
            estado = random.choice(estados)
            OrdenCompra.objects.create(
                proveedor=random.choice(proveedores),
                creado_por=perfil,
                estado=estado,
                fecha_recepcion=(
                    timezone.now() - timedelta(days=random.randint(0, 60))
                    if estado == 'recibida' else None
                ),
            )

        # -------------------------------------------------------------- #
        # 8. Kits de procedimiento con insumos
        # -------------------------------------------------------------- #
        kits_data = [
            ("Kit Endodoncia", ["Limas K-Flex 15-40", "Conos de Gutapercha",
                                "Cemento Sellador Endo", "Hipoclorito de Sodio 5%"]),
            ("Kit Restauración", ["Resina Compuesta A2 Filtek", "Ácido Grabador 37%",
                                  "Adhesivo Universal", "Tiras de Pulir"]),
            ("Kit Ortodoncia Inicial", ["Brackets Metálicos (Kit 20u)", "Arco NiTi 0.014",
                                        "Elásticos de Cadena", "Ligaduras Metálicas"]),
            ("Kit Cirugía Implante", ["Implante Titanio 4.0x10mm", "Pilar Hexagonal",
                                      "Kit Fresas Implante", "Membrana Colágeno"]),
            ("Kit Periodoncia", ["Curetas Gracey", "Sonda Periodontal",
                                 "Gel Antibacteriano Perio"]),
            ("Kit Bioseguridad", ["Guantes de Nitrilo Talla M (Caja 100u)",
                                  "Mascarillas Quirúrgicas (Caja 50u)",
                                  "Pechera Descartable (Pack 100u)",
                                  "Gorro Descartable (Caja 100u)"]),
            ("Kit Prótesis", ["Yeso Piedra Tipo IV", "Acrílico Base Prótesis",
                              "Cera Rosa Laboratorio", "Separador Yeso"]),
            ("Kit Radiología", ["Película Radiográfica Periapical",
                                "Revelador Radiográfico", "Fijador Radiográfico"]),
        ]
        productos_por_nombre = {p.nombre: p for p in productos}
        for kit_nombre, insumos in kits_data:
            kit = KitProcedimiento.objects.create(nombre=kit_nombre)
            for insumo_nombre in insumos:
                prod = productos_por_nombre.get(insumo_nombre)
                if prod:
                    KitDetalle.objects.create(
                        kit=kit,
                        producto=prod,
                        cantidad_necesaria=random.randint(1, 3),
                    )

        # -------------------------------------------------------------- #
        # Resumen
        # -------------------------------------------------------------- #
        self.stdout.write(self.style.SUCCESS(
            f"¡Base de datos poblada exitosamente!\n"
            f"  Categorías:   {Categoria.objects.count()}\n"
            f"  Ubicaciones:  {Ubicacion.objects.count()}\n"
            f"  Proveedores:  {Proveedor.objects.count()}\n"
            f"  Productos:    {Producto.objects.count()}\n"
            f"  Lotes:        {Lote.objects.count()}\n"
            f"  Movimientos:  {MovimientoInventario.objects.count()}\n"
            f"  Órdenes:      {OrdenCompra.objects.count()}\n"
            f"  Kits:         {KitProcedimiento.objects.count()}"
        ))
