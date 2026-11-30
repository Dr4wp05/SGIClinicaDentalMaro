"""
Migración de datos 0006: lleva las líneas de órdenes de compra al modelo
``DetalleOrdenCompra``.

Va separada de 0005 porque PostgreSQL no permite crear los índices diferidos de
0005 en la misma transacción en que se borran filas con FKs diferidas
("pending trigger events"). Es idempotente: puede ejecutarse más de una vez.
"""
from django.db import migrations


def migrar_lineas(apps, schema_editor):
    OrdenCompra = apps.get_model('inventario', 'OrdenCompra')
    Detalle = apps.get_model('inventario', 'DetalleOrdenCompra')
    Lote = apps.get_model('inventario', 'Lote')
    Movimiento = apps.get_model('inventario', 'MovimientoInventario')

    # a) Líneas históricas ya recibidas: se marca lo recibido
    for d in Detalle.objects.select_related('orden').all():
        if d.cantidad_recibida == 0 and (d.lote_recibido_id or d.orden.estado == 'recibida'):
            d.cantidad_recibida = d.cantidad
            d.save(update_fields=['cantidad_recibida'])

    # b) Líneas guardadas como lotes "PENDIENTE-OC-*" (stock 0, sin movimientos) → detalle
    marcadores = Lote.objects.filter(
        orden_compra__isnull=False, numero_lote__startswith='PENDIENTE-OC-', cantidad_actual=0
    )
    for lote in marcadores:
        if Movimiento.objects.filter(lote_id=lote.id).exists():
            continue
        if not Detalle.objects.filter(orden_id=lote.orden_compra_id, producto_id=lote.producto_id).exists():
            Detalle.objects.create(
                orden_id=lote.orden_compra_id,
                producto_id=lote.producto_id,
                cantidad=lote.cantidad_inicial,
                costo_unitario=lote.costo_unitario,
            )
        lote.delete()

    # c) Lotes reales recibidos por OC sin línea de detalle → línea recibida
    for lote in Lote.objects.filter(orden_compra__isnull=False).exclude(numero_lote__startswith='PENDIENTE-OC-'):
        if not Detalle.objects.filter(orden_id=lote.orden_compra_id, producto_id=lote.producto_id).exists():
            Detalle.objects.create(
                orden_id=lote.orden_compra_id,
                producto_id=lote.producto_id,
                cantidad=lote.cantidad_inicial,
                cantidad_recibida=lote.cantidad_inicial,
                costo_unitario=lote.costo_unitario,
                lote_recibido_id=lote.id,
            )

    # d) Órdenes parcialmente recibidas según el detalle
    for orden in OrdenCompra.objects.filter(estado='enviada'):
        lineas = list(Detalle.objects.filter(orden=orden))
        if lineas and any(l.cantidad_recibida for l in lineas):
            orden.estado = 'parcial'
            orden.save(update_fields=['estado'])


class Migration(migrations.Migration):

    dependencies = [
        ('inventario', '0005_reconciliar_esquema_recepciones_y_lotes'),
    ]

    operations = [
        migrations.RunPython(migrar_lineas, migrations.RunPython.noop),
    ]
