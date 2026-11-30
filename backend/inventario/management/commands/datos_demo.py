"""
Datos FICTICIOS para ver el Dashboard, BI, alertas, órdenes, lotes y kits con contenido.

    docker compose exec backend python manage.py datos_demo

- Repetible: se puede ejecutar varias veces; no duplica ni borra nada.
- Todo lo que crea lleva el prefijo "DEMO" (insumos, lotes, proveedor, kit).
- Usuarios de prueba (opcional): --con-usuarios crea demo_admin, demo_bodega y
  demo_dentista con la contraseña indicada en --clave-usuarios (o DEMO_PASSWORD).
- Solo se permite con DJANGO_DEBUG=True salvo que se pase --forzar.
"""
import datetime
import os
import random
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from inventario.models import (
    Categoria, DetalleOrdenCompra, KitDetalle, KitProcedimiento, Lote, MovimientoInventario,
    OrdenCompra, PerfilUsuario, Producto, Proveedor,
)

# código, nombre, categoría, unidad, stock mínimo, costo
INSUMOS = [
    ('DEMO-0001', 'DEMO Anestesia Articaína 4%', 'DEMO Anestésicos', 'cartucho', 20, 650),
    ('DEMO-0002', 'DEMO Gasa estéril 5x5', 'DEMO Desechables', 'unidad', 10, 120),
    ('DEMO-0003', 'DEMO Eyector de saliva', 'DEMO Desechables', 'unidad', 5, 80),
    ('DEMO-0004', 'DEMO Guantes nitrilo M', 'DEMO Bioseguridad', 'caja', 6, 5900),
    ('DEMO-0005', 'DEMO Mascarilla 3 pliegues', 'DEMO Bioseguridad', 'caja', 4, 3900),
    ('DEMO-0006', 'DEMO Resina compuesta A2', 'DEMO Restauración', 'unidad', 3, 18900),
    ('DEMO-0007', 'DEMO Lima endodóntica F2', 'DEMO Endodoncia', 'unidad', 8, 2500),
    ('DEMO-0008', 'DEMO Barniz flúor 5%', 'DEMO Prevención', 'tubo', 4, 9500),
]

# número de lote, código, cantidad, días hasta vencer (negativo = vencido)
LOTES = [
    ('DEMO-A1', 'DEMO-0001', 4, 400),     # crítico
    ('DEMO-G1', 'DEMO-0002', 30, 20),     # por vencer
    ('DEMO-G2', 'DEMO-0002', 40, 300),
    ('DEMO-E1', 'DEMO-0003', 50, 250),
    ('DEMO-V1', 'DEMO-0003', 6, -5),      # vencido con stock
    ('DEMO-GU1', 'DEMO-0004', 2, 500),    # crítico
    ('DEMO-MA1', 'DEMO-0005', 12, 365),
    ('DEMO-RE1', 'DEMO-0006', 5, 15),     # por vencer
    ('DEMO-LI1', 'DEMO-0007', 20, 700),
    ('DEMO-BF1', 'DEMO-0008', 1, -12),    # vencido y crítico
]


class Command(BaseCommand):
    help = 'Genera datos ficticios (prefijo DEMO) de forma repetible, sin borrar datos existentes.'

    def add_arguments(self, parser):
        parser.add_argument('--con-usuarios', action='store_true', help='Crea demo_admin, demo_bodega y demo_dentista.')
        parser.add_argument('--clave-usuarios', default=os.environ.get('DEMO_PASSWORD', ''),
                            help='Contraseña de los usuarios demo (o variable DEMO_PASSWORD).')
        parser.add_argument('--forzar', action='store_true', help='Permite ejecutarlo con DJANGO_DEBUG=False.')

    @transaction.atomic
    def handle(self, *args, **o):
        if not settings.DEBUG and not o['forzar']:
            raise CommandError('datos_demo es para desarrollo (DJANGO_DEBUG=True). Usa --forzar si sabes lo que haces.')
        hoy = timezone.localdate()
        random.seed(2026)  # mismos datos en cada equipo

        # --- Usuarios ---
        perfiles = {}
        if o['con_usuarios']:
            if len(o['clave_usuarios']) < 8:
                raise CommandError('Indica una contraseña de al menos 8 caracteres con --clave-usuarios o DEMO_PASSWORD.')
            for username, rol, nombre in [('demo_admin', 'ADMINISTRADOR', 'Admin'),
                                          ('demo_bodega', 'BODEGA', 'Bodega'),
                                          ('demo_dentista', 'DENTISTA', 'Dentista')]:
                u, _ = User.objects.get_or_create(username=username, defaults={
                    'first_name': nombre, 'last_name': 'Demo', 'email': f'{username}@example.com'})
                u.set_password(o['clave_usuarios'])
                u.is_active = True
                u.save()
                perfiles[rol], _ = PerfilUsuario.objects.update_or_create(user=u, defaults={'rol': rol})
        responsable = perfiles.get('ADMINISTRADOR') or PerfilUsuario.objects.filter(rol='ADMINISTRADOR').first() \
            or PerfilUsuario.objects.first()
        if not responsable:
            raise CommandError('No hay usuarios. Crea uno con "crear_administrador" o usa --con-usuarios.')

        # --- Catálogo ---
        prov, _ = Proveedor.objects.get_or_create(rut_empresa='76.999.999-9', defaults={
            'nombre_fantasia': 'DEMO Dental Supply', 'email': 'ventas@example.com'})
        productos = {}
        for cod, nombre, cat, unidad, minimo, _costo in INSUMOS:
            categoria, _ = Categoria.objects.get_or_create(nombre=cat)
            productos[cod], _ = Producto.objects.update_or_create(codigo_barras=cod, defaults={
                'nombre': nombre, 'categoria': categoria, 'proveedor_habitual': prov,
                'unidad_medida': unidad, 'stock_minimo': minimo, 'activo': True})
        costos = {cod: c for cod, *_r, c in INSUMOS}

        # --- Lotes (solo se crean si no existen) ---
        nuevos = 0
        for numero, cod, cant, dias in LOTES:
            _, creado = Lote.objects.get_or_create(numero_lote=numero, producto=productos[cod], defaults={
                'fecha_compra': hoy - datetime.timedelta(days=60),
                'fecha_vencimiento': hoy + datetime.timedelta(days=dias),
                'costo_unitario': costos[cod], 'cantidad_inicial': cant, 'cantidad_actual': cant,
                'agotado': cant == 0})
            nuevos += creado

        # --- Historial de 6 meses para el Panel BI (solo la primera vez) ---
        historico = Lote.objects.filter(numero_lote='DEMO-HIST', producto=productos['DEMO-0004']).first()
        if not historico:
            historico = Lote.objects.create(
                producto=productos['DEMO-0004'], numero_lote='DEMO-HIST', fecha_compra=hoy - datetime.timedelta(days=180),
                fecha_vencimiento=hoy + datetime.timedelta(days=400), costo_unitario=costos['DEMO-0004'],
                cantidad_inicial=0, cantidad_actual=0, agotado=True)
            for meses_atras in range(5, -1, -1):
                fecha = timezone.now() - datetime.timedelta(days=30 * meses_atras + 3)
                movs = [('ENTRADA', random.randint(25, 40)), ('CONSUMO', random.randint(12, 28)),
                        ('MERMA_PERDIDA', random.randint(0, 3))]
                for tipo, cant in movs:
                    if not cant:
                        continue
                    mov = MovimientoInventario.objects.create(
                        lote=historico, usuario=responsable, tipo_movimiento=tipo, cantidad=cant,
                        motivo_perdida='DEMO historial')
                    MovimientoInventario.objects.filter(pk=mov.pk).update(fecha_hora=fecha)
                    historico.cantidad_inicial += cant if tipo == 'ENTRADA' else 0
                    historico.cantidad_actual += cant if tipo == 'ENTRADA' else -cant
            historico.agotado = historico.cantidad_actual <= 0
            historico.save()

        # --- Órdenes: un borrador vacío (para "Completar orden") y una enviada ---
        if not OrdenCompra.objects.filter(proveedor=prov, estado='borrador', detalles__isnull=True).exists():
            OrdenCompra.objects.create(proveedor=prov, creado_por=responsable, estado='borrador')
        if not OrdenCompra.objects.filter(proveedor=prov, estado__in=['enviada', 'parcial']).exists():
            oc = OrdenCompra.objects.create(proveedor=prov, creado_por=responsable, estado='enviada')
            DetalleOrdenCompra.objects.create(orden=oc, producto=productos['DEMO-0004'], cantidad=10,
                                              costo_unitario=Decimal(costos['DEMO-0004']))

        # --- Kit ---
        kit, _ = KitProcedimiento.objects.get_or_create(nombre='DEMO Kit Exodoncia', defaults={
            'descripcion': 'Kit ficticio para pruebas', 'activo': True})
        for cod, n in [('DEMO-0001', 2), ('DEMO-0002', 4), ('DEMO-0003', 2)]:
            KitDetalle.objects.update_or_create(kit=kit, producto=productos[cod], defaults={'cantidad_necesaria': n})

        self.stdout.write(self.style.SUCCESS(
            f'Datos DEMO listos: {len(productos)} insumos, {nuevos} lotes nuevos, kit "{kit.nombre}".'
            + (' Usuarios: demo_admin, demo_bodega, demo_dentista.' if perfiles else '')
        ))
