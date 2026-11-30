"""
Pruebas del flujo de compras, recepción parcial, lotes bloqueados, conteo físico,
disponibilidad de kits y permisos de auditoría (datos ficticios).

Ejecutar:  docker exec maro_django python manage.py test inventario.tests_flujo_compras -v 2
"""
import datetime
import uuid

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import (
    Categoria, ConteoFisico, DetalleOrdenCompra, KitDetalle, KitProcedimiento, Lote,
    MovimientoInventario, OrdenCompra, PerfilUsuario, Producto, Proveedor,
    RecepcionCompra, RegistroAuditoria,
)

HOY = timezone.localdate()


def _usuario(username, rol):
    u = User.objects.create_user(username, password='x', first_name=username.title())
    PerfilUsuario.objects.create(user=u, rol=rol)
    c = APIClient()
    c.force_authenticate(u)
    return u, c


class Base(TestCase):
    def setUp(self):
        self.admin, self.api = _usuario('admin_demo', 'ADMINISTRADOR')
        self.bodega, self.api_bodega = _usuario('bodega_demo', 'BODEGA')
        self.dentista, self.api_dentista = _usuario('dentista_demo', 'DENTISTA')
        self.cat = Categoria.objects.create(nombre='Anestésicos DEMO')
        self.prov = Proveedor.objects.create(rut_empresa='76.111.111-1', nombre_fantasia='Proveedor DEMO')
        self.anest = Producto.objects.create(
            codigo_barras='DEMO-001', nombre='Anestesia DEMO', categoria=self.cat,
            proveedor_habitual=self.prov, stock_minimo=10,
        )
        self.gasa = Producto.objects.create(
            codigo_barras='DEMO-002', nombre='Gasa DEMO', categoria=self.cat,
            proveedor_habitual=self.prov, stock_minimo=5,
        )

    def lote(self, producto, numero, cantidad, dias=200, **kw):
        return Lote.objects.create(
            producto=producto, numero_lote=numero, fecha_compra=HOY,
            fecha_vencimiento=HOY + datetime.timedelta(days=dias), costo_unitario=1000,
            cantidad_inicial=cantidad, cantidad_actual=cantidad, **kw,
        )

    def stock(self, producto):
        return sum(Lote.objects.filter(producto=producto).values_list('cantidad_actual', flat=True))


class FlujoCompraRecepcionTests(Base):
    def test_recorrido_critico_borrador_envio_recepcion_parcial(self):
        self.lote(self.anest, 'A-STOCK', 2)  # 2 <= mínimo 10 → crítico

        # 1) El insumo aparece crítico, sin pedidos pendientes
        r = self.api.get('/api/alertas/criticos/')
        critico = next(c for c in r.data if c['id'] == self.anest.id)
        self.assertEqual(critico['faltante'], 8)
        self.assertEqual(critico['pedido_pendiente'], 0)
        self.assertFalse(critico['cubierto_por_pedidos'])

        # 2) Borrador sin líneas válidas → "completar" y no se puede enviar
        orden = OrdenCompra.objects.create(proveedor=self.prov, creado_por=self.admin.perfil)
        r = self.api.get(f'/api/ordenes-compra/{orden.id}/')
        self.assertTrue(r.data['requiere_completar'])
        r = self.api.post(f'/api/ordenes-compra/{orden.id}/cambiar_estado/', {'estado': 'enviada'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('líneas válidas', r.data['error'])

        # 3) Completar y enviar
        r = self.api.post(f'/api/ordenes-compra/{orden.id}/lineas/',
                          {'items': [{'producto': self.anest.id, 'cantidad': 10, 'costo_unitario': 1500}]}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(r.data['requiere_completar'])
        r = self.api.post(f'/api/ordenes-compra/{orden.id}/cambiar_estado/', {'estado': 'enviada'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)

        # El crítico ahora muestra el pedido pendiente y queda cubierto
        critico = next(c for c in self.api.get('/api/alertas/criticos/').data if c['id'] == self.anest.id)
        self.assertEqual(critico['pedido_pendiente'], 10)
        self.assertEqual(critico['ordenes_pendientes'][0]['orden_id'], orden.id)
        self.assertTrue(critico['cubierto_por_pedidos'])

        # 4) Recepción parcial: llegan 6 de 10
        detalle = orden.detalles.get()
        clave = uuid.uuid4().hex
        cuerpo = {'clave': clave, 'lineas': [{
            'detalle': detalle.id, 'cantidad': 6, 'numero_lote': 'REC-DEMO-1',
            'fecha_vencimiento': (HOY + datetime.timedelta(days=365)).isoformat(), 'costo_unitario': 1450,
        }]}
        r = self.api.post(f'/api/ordenes-compra/{orden.id}/recibir/', cuerpo, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['estado'], 'parcial')
        self.assertEqual(r.data['unidades_pendientes'], 4)
        self.assertEqual(self.stock(self.anest), 2 + 6)

        # 5) Doble clic / reintento con la misma clave: no vuelve a ingresar stock
        r2 = self.api.post(f'/api/ordenes-compra/{orden.id}/recibir/', cuerpo, format='json')
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.data['recepcion_duplicada'])
        self.assertEqual(self.stock(self.anest), 8)
        self.assertEqual(RecepcionCompra.objects.filter(orden=orden).count(), 1)
        self.assertEqual(MovimientoInventario.objects.filter(tipo_movimiento='ENTRADA', lote__orden_compra=orden).count(), 1)

        # No se puede recibir más de lo pendiente
        r = self.api.post(f'/api/ordenes-compra/{orden.id}/recibir/', {**cuerpo, 'clave': uuid.uuid4().hex,
                          'lineas': [{**cuerpo['lineas'][0], 'cantidad': 5}]}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('solo quedan 4', r.data['error'])

        # 6) Llega el saldo → recibida
        r = self.api.post(f'/api/ordenes-compra/{orden.id}/recibir/', {**cuerpo, 'clave': uuid.uuid4().hex,
                          'lineas': [{**cuerpo['lineas'][0], 'cantidad': 4, 'numero_lote': 'REC-DEMO-2'}]}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['estado'], 'recibida')
        self.assertEqual(r.data['unidades_pendientes'], 0)
        self.assertEqual(self.stock(self.anest), 12)

        # 7) Auditoría registra envío y recepciones
        acciones = list(RegistroAuditoria.objects.values_list('accion', flat=True))
        self.assertTrue(any('borrador → enviada' in a for a in acciones))
        self.assertEqual(sum('Recepción de OC' in a for a in acciones), 2)

    def test_recibir_requiere_orden_enviada_y_no_permite_cambiar_a_recibida_directo(self):
        orden = OrdenCompra.objects.create(proveedor=self.prov, creado_por=self.admin.perfil)
        DetalleOrdenCompra.objects.create(orden=orden, producto=self.gasa, cantidad=3)
        r = self.api.post(f'/api/ordenes-compra/{orden.id}/recibir/', {'clave': uuid.uuid4().hex, 'lineas': [
            {'detalle': orden.detalles.get().id, 'cantidad': 1, 'numero_lote': 'X',
             'fecha_vencimiento': (HOY + datetime.timedelta(days=90)).isoformat()}]}, format='json')
        self.assertEqual(r.status_code, 400)
        r = self.api.post(f'/api/ordenes-compra/{orden.id}/cambiar_estado/', {'estado': 'recibida'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_dentista_no_puede_gestionar_ordenes(self):
        r = self.api_dentista.post('/api/ordenes-compra/crear-manual/', {
            'proveedor': self.prov.id, 'items': [{'producto': self.gasa.id, 'cantidad': 1}]}, format='json')
        self.assertEqual(r.status_code, 403)

    def test_orden_historica_sin_detalle_queda_para_revision(self):
        orden = OrdenCompra.objects.create(proveedor=self.prov, creado_por=self.admin.perfil, estado='recibida')
        r = self.api.get(f'/api/ordenes-compra/{orden.id}/')
        self.assertTrue(r.data['requiere_revision'])
        self.assertFalse(r.data['requiere_completar'])


class LotesTests(Base):
    def test_lote_bloqueado_excluido_de_consumo_manual_y_fefo(self):
        viejo = self.lote(self.gasa, 'G-VIEJO', 5, dias=30)    # vence antes: FEFO lo tomaría primero
        nuevo = self.lote(self.gasa, 'G-NUEVO', 5, dias=300)
        r = self.api_bodega.post(f'/api/lotes/{viejo.id}/bloquear/', {'motivo': 'Cuarentena por envase dañado'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertTrue(r.data['bloqueado'])

        # Consumo manual rechazado
        r = self.api.post('/api/movimientos/', {'lote': viejo.id, 'tipo_movimiento': 'CONSUMO', 'cantidad': 1}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('bloqueado', r.data['error'])

        # FEFO de kit usa el lote no bloqueado
        kit = KitProcedimiento.objects.create(nombre='Kit DEMO')
        KitDetalle.objects.create(kit=kit, producto=self.gasa, cantidad_necesaria=2)
        r = self.api.post(f'/api/kits/{kit.id}/consumir/', {}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        viejo.refresh_from_db(); nuevo.refresh_from_db()
        self.assertEqual(viejo.cantidad_actual, 5)
        self.assertEqual(nuevo.cantidad_actual, 3)

        # Selector "utilizables" no lo ofrece
        ids = [l['id'] for l in self.api.get('/api/lotes/', {'producto': self.gasa.id, 'utilizables': 1}).data]
        self.assertNotIn(viejo.id, ids)

        # Trazabilidad: historial con bloqueo y consumo de kit en el otro lote
        t = self.api.get('/api/lotes/trazabilidad/', {'codigo': 'G-VIEJO'}).data[0]
        self.assertTrue(t['bloqueado'])
        self.assertEqual(t['historial'][0]['tipo'], 'BLOQUEO')
        t2 = self.api.get('/api/lotes/trazabilidad/', {'codigo': 'G-NUEVO'}).data[0]
        self.assertEqual(len(t2['consumos_kit']), 1)

        # Desbloqueo conserva el historial
        self.api.post(f'/api/lotes/{viejo.id}/desbloquear/', {'motivo': 'Revisado: envase OK'}, format='json')
        t = self.api.get('/api/lotes/trazabilidad/', {'id': viejo.id}).data[0]
        self.assertEqual([h['tipo'] for h in t['historial']], ['DESBLOQUEO', 'BLOQUEO'])

    def test_retiro_de_lote_vencido(self):
        vencido = self.lote(self.gasa, 'G-VENC', 7, dias=-3)
        r = self.api_bodega.post(f'/api/lotes/{vencido.id}/retirar/', {'motivo': 'Vencido, enviado a destrucción'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        vencido.refresh_from_db()
        self.assertEqual(vencido.cantidad_actual, 0)
        mov = MovimientoInventario.objects.get(lote=vencido)
        self.assertEqual((mov.tipo_movimiento, mov.cantidad), ('MERMA_VENCIMIENTO', 7))
        r = self.api_bodega.post(f'/api/lotes/{vencido.id}/retirar/', {'motivo': 'segundo intento'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_conteo_fisico_requiere_aprobacion_de_administrador(self):
        lote = self.lote(self.gasa, 'G-CONTEO', 20)
        r = self.api_bodega.post('/api/conteos/', {'lote': lote.id, 'cantidad_contada': 17, 'motivo': 'Conteo mensual'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['diferencia'], -3)
        lote.refresh_from_db()
        self.assertEqual(lote.cantidad_actual, 20)  # no cambia hasta aprobar

        conteo_id = r.data['id']
        self.assertEqual(self.api_bodega.post(f'/api/conteos/{conteo_id}/aprobar/').status_code, 403)
        r = self.api.post(f'/api/conteos/{conteo_id}/aprobar/', {'comentario': 'OK'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        lote.refresh_from_db()
        self.assertEqual(lote.cantidad_actual, 17)
        ajuste = MovimientoInventario.objects.get(lote=lote, tipo_movimiento='AJUSTE')
        self.assertEqual(ajuste.cantidad, -3)
        self.assertEqual(ConteoFisico.objects.get(pk=conteo_id).revisado_por, self.admin.perfil)


class KitsTests(Base):
    def test_disponibilidad_limitante_y_borrador_con_pendientes(self):
        kit = KitProcedimiento.objects.create(nombre='Kit Endo DEMO')
        KitDetalle.objects.create(kit=kit, producto=self.anest, cantidad_necesaria=2)
        KitDetalle.objects.create(kit=kit, producto=self.gasa, cantidad_necesaria=4)
        self.lote(self.anest, 'A1', 10)                    # alcanza para 5
        self.lote(self.gasa, 'G1', 9)                      # alcanza para 2 → limitante
        self.lote(self.gasa, 'G-BLOQ', 50, bloqueado=True)  # no cuenta
        self.lote(self.gasa, 'G-VENC', 50, dias=-1)         # no cuenta

        d = self.api.get(f'/api/kits/{kit.id}/disponibilidad/', {'cantidad': 4}).data
        self.assertEqual(d['kits_completos'], 2)
        self.assertEqual(d['limitantes'][0]['producto_id'], self.gasa.id)
        self.assertEqual(d['limitantes'][0]['faltan_para_siguiente'], 3)   # 12 - 9
        gasa = next(f for f in d['insumos'] if f['producto_id'] == self.gasa.id)
        self.assertEqual(gasa['faltante'], 7)                               # 16 - 9

        # Ya hay 5 gasas pedidas → el borrador solo pide 2
        orden = OrdenCompra.objects.create(proveedor=self.prov, creado_por=self.admin.perfil, estado='enviada')
        DetalleOrdenCompra.objects.create(orden=orden, producto=self.gasa, cantidad=5)
        r = self.api.post(f'/api/kits/{kit.id}/generar-borrador/', {'cantidad': 4}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        nueva = OrdenCompra.objects.get(pk=r.data['ordenes'][0])
        self.assertEqual(list(nueva.detalles.values_list('producto_id', 'cantidad')), [(self.gasa.id, 2)])


class AuditoriaPermisosTests(Base):
    def test_solo_administrador(self):
        for url in ('/api/auditoria/', '/api/auditoria/resumen/', '/api/auditoria/exportar/'):
            self.assertEqual(self.api_bodega.get(url).status_code, 403, url)
            self.assertEqual(self.api_dentista.get(url).status_code, 403, url)
            self.assertEqual(self.api.get(url).status_code, 200, url)

    def test_filtro_cambios_inventario_y_compras(self):
        RegistroAuditoria.objects.create(categoria='INVENTARIO', accion='Recepción de OC #1', usuario=self.admin)
        RegistroAuditoria.objects.create(categoria='INVENTARIO', accion='Acceso al módulo Insumos', usuario=self.admin)
        RegistroAuditoria.objects.create(categoria='AUTENTICACION', accion='Cierre de sesión', usuario=self.admin)
        r = self.api.get('/api/auditoria/', {'grupo': 'inventario_compras'})
        self.assertEqual([x['accion'] for x in r.data['results']], ['Recepción de OC #1'])


class ComandosTests(TestCase):
    def test_datos_demo_es_repetible(self):
        from django.core.management import call_command
        from io import StringIO
        for _ in range(2):
            call_command('datos_demo', con_usuarios=True, clave_usuarios='ClaveDemo-123', forzar=True, stdout=StringIO())  # el test runner usa DEBUG=False
        self.assertEqual(Producto.objects.filter(codigo_barras__startswith='DEMO-').count(), 8)
        self.assertEqual(Lote.objects.filter(numero_lote='DEMO-A1').count(), 1)
        self.assertEqual(KitProcedimiento.objects.filter(nombre='DEMO Kit Exodoncia').count(), 1)
        self.assertEqual(User.objects.get(username='demo_admin').perfil.rol, 'ADMINISTRADOR')
        # El historial para BI se crea una sola vez
        self.assertEqual(Lote.objects.filter(numero_lote='DEMO-HIST').count(), 1)
        # Genera alertas: críticos, vencidos y por vencer
        r = APIClient(); r.force_authenticate(User.objects.get(username='demo_admin'))
        resumen = r.get('/api/alertas/resumen/').data
        self.assertGreater(resumen['stock_critico'], 0)
        self.assertGreater(resumen['vencidos'], 0)
        self.assertGreater(resumen['por_vencer'], 0)

    def test_crear_administrador(self):
        import os
        from io import StringIO
        from django.core.management import call_command
        os.environ['DJANGO_ADMIN_PASSWORD'] = 'Admin-Seguro-2026'
        try:
            call_command('crear_administrador', username='jefe', email='jefe@example.com', stdout=StringIO())
        finally:
            del os.environ['DJANGO_ADMIN_PASSWORD']
        u = User.objects.get(username='jefe')
        self.assertTrue(u.check_password('Admin-Seguro-2026'))
        self.assertEqual(u.perfil.rol, 'ADMINISTRADOR')
