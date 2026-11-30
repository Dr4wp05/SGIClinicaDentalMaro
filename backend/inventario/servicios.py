"""
Reglas de negocio de inventario y compras, separadas de las vistas para poder
reutilizarlas y probarlas: stock utilizable, pedidos pendientes, recepción
parcial idempotente, bloqueo/retiro de lotes, conteo físico y disponibilidad de kits.
"""
import datetime
from collections import defaultdict
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import (
    ConteoFisico, DetalleOrdenCompra, EventoLote, KitProcedimiento, Lote,
    MovimientoInventario, OrdenCompra, Producto, RecepcionCompra, RecepcionLinea,
)

ESTADOS_ABIERTOS = ('borrador', 'enviada', 'parcial')


class ErrorNegocio(Exception):
    """Error de validación que se devuelve al cliente con status 400."""


# ---------------------------------------------------------------------------
# Stock
# ---------------------------------------------------------------------------
def lotes_utilizables(producto_ids=None, para_actualizar=False):
    """Lotes con saldo, no bloqueados y no vencidos (base del FEFO)."""
    qs = Lote.objects.filter(
        cantidad_actual__gt=0, agotado=False, bloqueado=False,
        fecha_vencimiento__gte=timezone.localdate(),
    )
    if producto_ids is not None:
        qs = qs.filter(producto_id__in=producto_ids)
    if para_actualizar:
        qs = qs.select_for_update()
    return qs.order_by('fecha_vencimiento', 'id')


def stock_utilizable_por_producto(producto_ids):
    filas = (
        lotes_utilizables(producto_ids)
        .values('producto_id')
        .annotate(total=Coalesce(Sum('cantidad_actual'), 0))
    )
    return {f['producto_id']: f['total'] for f in filas}


def stock_total_por_producto(producto_ids):
    filas = (
        Lote.objects.filter(producto_id__in=producto_ids)
        .values('producto_id')
        .annotate(total=Coalesce(Sum('cantidad_actual'), 0))
    )
    return {f['producto_id']: f['total'] for f in filas}


def ultimo_costo(producto):
    lote = (
        Lote.objects.filter(producto=producto, costo_unitario__gt=0)
        .order_by('-fecha_compra', '-id').first()
    )
    if lote:
        return lote.costo_unitario
    linea = DetalleOrdenCompra.objects.filter(producto=producto, costo_unitario__gt=0).order_by('-id').first()
    return linea.costo_unitario if linea else Decimal('0')


# ---------------------------------------------------------------------------
# Pedidos pendientes
# ---------------------------------------------------------------------------
def pedidos_pendientes(producto_ids):
    """
    Por producto: unidades aún no recibidas en órdenes abiertas
    (borrador, enviada o parcial) y el detalle de esas órdenes.
    """
    lineas = (
        DetalleOrdenCompra.objects
        .filter(producto_id__in=producto_ids, orden__estado__in=ESTADOS_ABIERTOS, cantidad__gt=F('cantidad_recibida'))
        .select_related('orden', 'orden__proveedor')
        .order_by('orden__fecha_creacion')
    )
    resultado = defaultdict(lambda: {'total': 0, 'ordenes': []})
    for l in lineas:
        r = resultado[l.producto_id]
        r['total'] += l.pendiente
        r['ordenes'].append({
            'orden_id': l.orden_id,
            'estado': l.orden.estado,
            'proveedor': l.orden.proveedor.nombre_fantasia,
            'pendiente': l.pendiente,
            'fecha': l.orden.fecha_creacion,
        })
    return resultado


def detalle_criticos():
    """Insumos bajo mínimo con cuánto falta y qué ya está pedido."""
    productos = list(Producto.objects.filter(activo=True).select_related('proveedor_habitual', 'categoria'))
    ids = [p.id for p in productos]
    stock = stock_total_por_producto(ids)
    criticos = [p for p in productos if stock.get(p.id, 0) <= p.stock_minimo]
    pend = pedidos_pendientes([p.id for p in criticos])
    salida = []
    for p in criticos:
        s = stock.get(p.id, 0)
        faltante = max(p.stock_minimo - s, 0)
        objetivo = p.stock_minimo * 2  # se repone hasta el doble del mínimo
        pendiente = pend[p.id]['total'] if p.id in pend else 0
        sugerido = max(objetivo - s - pendiente, 0)
        salida.append({
            'id': p.id,
            'nombre': p.nombre,
            'unidad_medida': p.unidad_medida,
            'categoria_nombre': p.categoria.nombre if p.categoria_id else None,
            'proveedor_id': p.proveedor_habitual_id,
            'proveedor_nombre': p.proveedor_habitual.nombre_fantasia if p.proveedor_habitual_id else None,
            'stock_total': s,
            'stock_minimo': p.stock_minimo,
            'faltante': faltante,
            'pedido_pendiente': pendiente,
            'ordenes_pendientes': pend[p.id]['ordenes'] if p.id in pend else [],
            'cubierto_por_pedidos': s + pendiente > p.stock_minimo,
            'cantidad_sugerida': sugerido,
            'costo_sugerido': float(ultimo_costo(p)),
        })
    salida.sort(key=lambda x: (x['cubierto_por_pedidos'], -x['faltante']))
    return salida


# ---------------------------------------------------------------------------
# Órdenes de compra
# ---------------------------------------------------------------------------
def validar_items(items):
    """Normaliza [{producto, cantidad, costo_unitario}] y valida cada línea."""
    if not isinstance(items, list) or not items:
        raise ErrorNegocio('Agrega al menos un insumo a la orden.')
    limpios, vistos = [], set()
    for i, item in enumerate(items, start=1):
        try:
            producto_id = int(item.get('producto'))
            cantidad = int(item.get('cantidad'))
            costo = Decimal(str(item.get('costo_unitario') or 0))
        except (TypeError, ValueError, AttributeError, InvalidOperation):
            raise ErrorNegocio(f'El ítem {i} tiene datos inválidos.')
        if cantidad <= 0:
            raise ErrorNegocio(f'La cantidad del ítem {i} debe ser mayor a 0.')
        if costo < 0:
            raise ErrorNegocio(f'El costo del ítem {i} no puede ser negativo.')
        if producto_id in vistos:
            raise ErrorNegocio(f'El insumo del ítem {i} está repetido.')
        producto = Producto.objects.filter(pk=producto_id, activo=True).first()
        if not producto:
            raise ErrorNegocio(f'El insumo del ítem {i} no existe o está inactivo.')
        vistos.add(producto_id)
        limpios.append((producto, cantidad, costo))
    return limpios


def crear_orden(proveedor, perfil, items):
    with transaction.atomic():
        orden = OrdenCompra.objects.create(proveedor=proveedor, creado_por=perfil, estado='borrador')
        for producto, cantidad, costo in items:
            DetalleOrdenCompra.objects.create(orden=orden, producto=producto, cantidad=cantidad, costo_unitario=costo)
    return orden


def reemplazar_lineas(orden, items):
    """'Completar orden': solo en borrador; reemplaza todas las líneas."""
    with transaction.atomic():
        orden = OrdenCompra.objects.select_for_update().get(pk=orden.pk)
        if orden.estado != 'borrador':
            raise ErrorNegocio('Solo se pueden editar las líneas de una orden en borrador.')
        orden.detalles.all().delete()
        for producto, cantidad, costo in items:
            DetalleOrdenCompra.objects.create(orden=orden, producto=producto, cantidad=cantidad, costo_unitario=costo)
    return orden


def validar_envio(orden):
    if orden.estado != 'borrador':
        raise ErrorNegocio('Solo se puede enviar una orden en borrador.')
    if not orden.lineas_validas().exists():
        raise ErrorNegocio(
            'La orden no tiene líneas válidas (insumo activo y cantidad mayor a 0). Complétala antes de enviarla.'
        )


def _parse_fecha(valor, etiqueta):
    try:
        return datetime.date.fromisoformat(str(valor))
    except (TypeError, ValueError):
        raise ErrorNegocio(f'{etiqueta}: fecha de vencimiento inválida.')


def recibir_orden(orden_id, perfil, clave, lineas, observacion=''):
    """
    Recepción parcial o total, idempotente por ``clave``.

    Devuelve (recepcion, creada). Si la clave ya se usó, no vuelve a ingresar
    stock y devuelve la recepción original con creada=False.
    """
    clave = (clave or '').strip()
    if not (8 <= len(clave) <= 64):
        raise ErrorNegocio('Falta la clave de la recepción (idempotencia).')

    existente = RecepcionCompra.objects.filter(clave=clave).first()
    if existente:
        if existente.orden_id != int(orden_id):
            raise ErrorNegocio('La clave de recepción ya se usó en otra orden.')
        return existente, False

    if not isinstance(lineas, list) or not lineas:
        raise ErrorNegocio('Indica al menos una línea a recibir.')

    try:
        with transaction.atomic():
            # Bloqueo de la orden: dos peticiones simultáneas se procesan en serie
            orden = OrdenCompra.objects.select_for_update().get(pk=orden_id)
            if RecepcionCompra.objects.filter(clave=clave).exists():
                return RecepcionCompra.objects.get(clave=clave), False
            if orden.estado not in ('enviada', 'parcial'):
                raise ErrorNegocio('Solo se pueden recibir órdenes enviadas o parcialmente recibidas.')

            detalles = {d.id: d for d in orden.detalles.select_for_update().select_related('producto')}
            recepcion = RecepcionCompra.objects.create(
                orden=orden, clave=clave, usuario=perfil, observacion=(observacion or '')[:1000]
            )
            hoy = timezone.localdate()
            usados = set()
            for i, l in enumerate(lineas, start=1):
                etiqueta = f'Línea {i}'
                try:
                    detalle_id = int(l.get('detalle'))
                    cantidad = int(l.get('cantidad'))
                except (TypeError, ValueError, AttributeError):
                    raise ErrorNegocio(f'{etiqueta}: datos inválidos.')
                detalle = detalles.get(detalle_id)
                if not detalle:
                    raise ErrorNegocio(f'{etiqueta}: no pertenece a esta orden.')
                if detalle_id in usados:
                    raise ErrorNegocio(f'{etiqueta}: la línea está repetida.')
                usados.add(detalle_id)
                if cantidad <= 0:
                    raise ErrorNegocio(f'{etiqueta}: la cantidad debe ser mayor a 0.')
                if cantidad > detalle.pendiente:
                    raise ErrorNegocio(
                        f'{etiqueta} ({detalle.producto.nombre}): llegan {cantidad} pero solo quedan '
                        f'{detalle.pendiente} por recibir.'
                    )
                numero_lote = (l.get('numero_lote') or '').strip()
                if not numero_lote:
                    raise ErrorNegocio(f'{etiqueta}: indica el número de lote.')
                vencimiento = _parse_fecha(l.get('fecha_vencimiento'), etiqueta)
                if vencimiento <= hoy:
                    raise ErrorNegocio(f'{etiqueta}: el lote recibido ya está vencido.')
                try:
                    costo = Decimal(str(l.get('costo_unitario') if l.get('costo_unitario') not in (None, '') else detalle.costo_unitario))
                except InvalidOperation:
                    raise ErrorNegocio(f'{etiqueta}: costo inválido.')
                if costo < 0:
                    raise ErrorNegocio(f'{etiqueta}: el costo no puede ser negativo.')

                lote = Lote.objects.create(
                    producto=detalle.producto, orden_compra=orden, numero_lote=numero_lote[:100],
                    fecha_compra=hoy, fecha_vencimiento=vencimiento, costo_unitario=costo,
                    cantidad_inicial=cantidad, cantidad_actual=cantidad, agotado=False,
                )
                MovimientoInventario.objects.create(
                    lote=lote, usuario=perfil, tipo_movimiento='ENTRADA', cantidad=cantidad,
                    motivo_perdida=f'Recepción OC #{orden.id} (recepción {recepcion.id})',
                )
                RecepcionLinea.objects.create(recepcion=recepcion, detalle=detalle, lote=lote, cantidad=cantidad)
                detalle.cantidad_recibida += cantidad
                detalle.lote_recibido = lote
                detalle.save(update_fields=['cantidad_recibida', 'lote_recibido'])

            pendiente_total = sum(d.pendiente for d in detalles.values())
            if pendiente_total == 0:
                orden.estado = 'recibida'
                orden.fecha_recepcion = timezone.now()
            else:
                orden.estado = 'parcial'
            orden.save(update_fields=['estado', 'fecha_recepcion'])
            return recepcion, True
    except IntegrityError:
        # Carrera con la misma clave: la otra petición ya la registró
        existente = RecepcionCompra.objects.filter(clave=clave).first()
        if existente:
            return existente, False
        raise


# ---------------------------------------------------------------------------
# Lotes: bloqueo, retiro, conteo
# ---------------------------------------------------------------------------
def _motivo(motivo):
    motivo = (motivo or '').strip()
    if len(motivo) < 5:
        raise ErrorNegocio('Indica un motivo (mínimo 5 caracteres).')
    return motivo[:1000]


def bloquear_lote(lote_id, perfil, motivo, bloquear=True):
    motivo = _motivo(motivo)
    with transaction.atomic():
        lote = Lote.objects.select_for_update().get(pk=lote_id)
        if lote.bloqueado == bloquear:
            raise ErrorNegocio('El lote ya está bloqueado.' if bloquear else 'El lote no está bloqueado.')
        lote.bloqueado = bloquear
        lote.motivo_bloqueo = motivo if bloquear else None
        lote.fecha_bloqueo = timezone.now() if bloquear else None
        lote.bloqueado_por = perfil if bloquear else None
        lote.save(update_fields=['bloqueado', 'motivo_bloqueo', 'fecha_bloqueo', 'bloqueado_por'])
        EventoLote.objects.create(lote=lote, tipo='BLOQUEO' if bloquear else 'DESBLOQUEO', motivo=motivo, usuario=perfil)
    return lote


def retirar_lote(lote_id, perfil, motivo):
    """Saca todo el saldo de un lote (p. ej. vencido) como merma por vencimiento."""
    motivo = _motivo(motivo)
    with transaction.atomic():
        lote = Lote.objects.select_for_update().get(pk=lote_id)
        if lote.cantidad_actual <= 0:
            raise ErrorNegocio('El lote no tiene saldo que retirar.')
        cantidad = lote.cantidad_actual
        tipo = 'MERMA_VENCIMIENTO' if lote.fecha_vencimiento < timezone.localdate() else 'MERMA_PERDIDA'
        lote.cantidad_actual = 0
        lote.agotado = True
        lote.fecha_agotado = timezone.now()
        lote.save(update_fields=['cantidad_actual', 'agotado', 'fecha_agotado'])
        mov = MovimientoInventario.objects.create(
            lote=lote, usuario=perfil, tipo_movimiento=tipo, cantidad=cantidad, motivo_perdida=f'Retiro: {motivo}'
        )
        EventoLote.objects.create(lote=lote, tipo='RETIRO', motivo=f'{cantidad} u. retiradas. {motivo}', usuario=perfil)
    return lote, mov


def registrar_conteo(lote_id, perfil, cantidad_contada, motivo):
    motivo = _motivo(motivo)
    try:
        cantidad_contada = int(cantidad_contada)
    except (TypeError, ValueError):
        raise ErrorNegocio('La cantidad contada debe ser un número entero.')
    if cantidad_contada < 0:
        raise ErrorNegocio('La cantidad contada no puede ser negativa.')
    with transaction.atomic():
        lote = Lote.objects.select_for_update().get(pk=lote_id)
        if lote.conteos.filter(estado='PENDIENTE').exists():
            raise ErrorNegocio('Este lote ya tiene un conteo pendiente de aprobación.')
        return ConteoFisico.objects.create(
            lote=lote, cantidad_sistema=lote.cantidad_actual, cantidad_contada=cantidad_contada,
            motivo=motivo, contado_por=perfil,
        )


def revisar_conteo(conteo_id, perfil, aprobar, comentario=''):
    """
    Aprobar aplica la diferencia (contado - sistema al momento del conteo) sobre el
    stock actual como movimiento de AJUSTE. Rechazar no toca el stock.
    """
    with transaction.atomic():
        conteo = ConteoFisico.objects.select_for_update().select_related('lote').get(pk=conteo_id)
        if conteo.estado != 'PENDIENTE':
            raise ErrorNegocio('El conteo ya fue revisado.')
        conteo.revisado_por = perfil
        conteo.fecha_revision = timezone.now()
        conteo.comentario_revision = (comentario or '')[:1000]
        if not aprobar:
            conteo.estado = 'RECHAZADO'
            conteo.save()
            return conteo, None
        lote = Lote.objects.select_for_update().get(pk=conteo.lote_id)
        ajuste = conteo.diferencia
        nuevo = lote.cantidad_actual + ajuste
        if nuevo < 0:
            raise ErrorNegocio(
                f'El ajuste ({ajuste}) dejaría el lote en negativo: el stock cambió desde el conteo. Recházalo y cuenta de nuevo.'
            )
        mov = None
        if ajuste != 0:
            lote.cantidad_actual = nuevo
            lote.agotado = nuevo == 0
            lote.fecha_agotado = timezone.now() if nuevo == 0 else None
            lote.save(update_fields=['cantidad_actual', 'agotado', 'fecha_agotado'])
            mov = MovimientoInventario.objects.create(
                lote=lote, usuario=perfil, tipo_movimiento='AJUSTE', cantidad=ajuste,
                motivo_perdida=f'Conteo físico #{conteo.id}: {conteo.motivo}',
            )
        conteo.estado = 'APROBADO'
        conteo.cantidad_ajustada = ajuste
        conteo.save()
        return conteo, mov


# ---------------------------------------------------------------------------
# Kits
# ---------------------------------------------------------------------------
def disponibilidad_kit(kit, cantidad_solicitada=1):
    insumos = list(kit.insumos.select_related('producto', 'producto__proveedor_habitual'))
    ids = [d.producto_id for d in insumos]
    stock = stock_utilizable_por_producto(ids)
    pend = pedidos_pendientes(ids)
    filas = []
    for d in insumos:
        nec = max(d.cantidad_necesaria, 0)
        s = stock.get(d.producto_id, 0)
        posibles = s // nec if nec else None
        requerido = nec * cantidad_solicitada
        faltante = max(requerido - s, 0)
        pendiente = pend[d.producto_id]['total'] if d.producto_id in pend else 0
        filas.append({
            'producto_id': d.producto_id,
            'producto_nombre': d.producto.nombre,
            'unidad_medida': d.producto.unidad_medida,
            'proveedor_id': d.producto.proveedor_habitual_id,
            'proveedor_nombre': d.producto.proveedor_habitual.nombre_fantasia if d.producto.proveedor_habitual_id else None,
            'cantidad_por_kit': nec,
            'stock_utilizable': s,
            'kits_posibles': posibles,
            'requerido': requerido,
            'faltante': faltante,
            'pedido_pendiente': pendiente,
            'faltante_neto': max(faltante - pendiente, 0),
        })
    con_necesidad = [f for f in filas if f['kits_posibles'] is not None]
    kits_completos = min((f['kits_posibles'] for f in con_necesidad), default=0)
    limitantes = []
    for f in con_necesidad:
        if f['kits_posibles'] == kits_completos:
            f['es_limitante'] = True
            limitantes.append({
                'producto_id': f['producto_id'],
                'producto_nombre': f['producto_nombre'],
                'faltan_para_siguiente': f['cantidad_por_kit'] * (kits_completos + 1) - f['stock_utilizable'],
            })
        else:
            f['es_limitante'] = False
    return {
        'kit_id': kit.id,
        'kit_nombre': kit.nombre,
        'cantidad_solicitada': cantidad_solicitada,
        'kits_completos': kits_completos if insumos else 0,
        'limitantes': limitantes,
        'insumos': filas,
        'puede_preparar': all(f['faltante'] == 0 for f in filas) and bool(insumos),
    }
