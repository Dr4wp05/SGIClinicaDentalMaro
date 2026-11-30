from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import (
    NotFound, AuthenticationFailed, ValidationError as DRFValidationError,
)
from rest_framework.pagination import PageNumberPagination
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken
from django.utils import timezone
from django.db import transaction
from django.db.models import Sum, F, ExpressionWrapper, DecimalField, Q, Count, Max
from django.db.models.functions import TruncDate
import datetime
from django.db.models.functions import Coalesce
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.conf import settings
from django.utils.crypto import get_random_string
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
import pandas as pd
from django.http import HttpResponse
from rest_framework.parsers import MultiPartParser, FormParser
from .models import KitProcedimiento, KitDetalle, Lote, MovimientoInventario, PerfilUsuario, OTPCode

from .models import Producto, Lote, Categoria, MovimientoInventario, Proveedor, PerfilUsuario, OrdenCompra, RegistroAuditoria, ConteoFisico
from .services.dolar import obtener_dolar_clp
from .audit import registrar_log, AuditoriaAccesoMixin
from .permisos import EsAdministrador, EsGestorInventario
from . import servicios
from decimal import Decimal
from .excel import Columna, construir_libro, respuesta_excel, a_fecha
from .serializers import (
    ConteoFisicoSerializer, EventoLoteSerializer,
    ProductoSerializer, LoteSerializer, CategoriaSerializer,
    MovimientoInventarioSerializer, ProveedorSerializer, OrdenCompraSerializer,
    CustomTokenObtainPairSerializer, KitProcedimientoSerializer, KitDetalleSerializer,
    VerifyOTPSerializer, AlertaVencimientoSerializer, AlertaStockCriticoSerializer,
    RegistroAuditoriaSerializer
)
from .emails import enviar_otp_login, enviar_otp_recuperacion, enviar_bienvenida
from .auth_serializers import (
    RecuperarSolicitarSerializer,
    RecuperarVerificarSerializer,
    RecuperarRestablecerSerializer,
    RegistroUsuarioSerializer,
)

class CustomTokenObtainPairView(TokenObtainPairView):
    """
    Paso 1 del login: valida credenciales, genera OTP y lo envía por correo.
    NO emite tokens JWT todavía.
    """
    serializer_class = CustomTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        username_intento = (request.data.get('username') or '').strip()

        try:
            serializer.is_valid(raise_exception=True)
        except (AuthenticationFailed, DRFValidationError):
            # Login fallido: se audita con el usuario si existe en el sistema
            usuario_fallido = User.objects.filter(username__iexact=username_intento).first()
            registrar_log(
                'AUTENTICACION',
                'Inicio de sesión fallido',
                usuario=usuario_fallido,
                detalle=f'Credenciales inválidas para "{username_intento or "(vacío)"}".',
                resultado='ERROR',
                request=request,
            )
            raise

        username = serializer.validated_data['username']
        user = User.objects.get(username=username)
        otp = OTPCode.generar_para(user)

        # Envío por correo con plantilla HTML corporativa
        enviado = enviar_otp_login(user, otp.codigo)

        # En modo DEBUG, imprimir en consola para facilitar pruebas
        if settings.DEBUG:
            print(f"[MFA] OTP para {user.username}: {otp.codigo} (email enviado: {enviado})")

        registrar_log(
            'AUTENTICACION',
            'Credenciales válidas – OTP MFA despachado',
            usuario=user,
            detalle=f'Canal de envío: {"correo" if enviado else "consola/fallback"}.',
            request=request,
        )

        return Response({
            'mfa_required': True,
            # Alias de compatibilidad con el frontend existente (authStore.otpRequired)
            'otp_required': True,
            'username': user.username,
            'email_masked': self._mask_email(user.email),
            'email_enviado': enviado,
        }, status=status.HTTP_200_OK)

    @staticmethod
    def _mask_email(email):
        if not email or '@' not in email:
            return ''
        local, domain = email.split('@', 1)
        if len(local) <= 2:
            masked = local[0] + '*'
        else:
            masked = local[0] + '*' * (len(local) - 2) + local[-1]
        return f"{masked}@{domain}"


class VerifyOTPView(APIView):
    """
    Paso 2 del login: valida el OTP y emite el par JWT.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data['username']
        codigo = serializer.validated_data['otp']

        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            registrar_log(
                'AUTENTICACION',
                'Verificación MFA fallida',
                detalle=f'Usuario inexistente: "{username}".',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'Usuario no encontrado.'}, status=status.HTTP_400_BAD_REQUEST)

        # ⚠️ CÓDIGO MAESTRO SOLO PARA DESARROLLO (DEBUG=True).
        # En producción (DEBUG=False) esta rama se ignora por completo.
        if settings.DEBUG and codigo == '123456':
            registrar_log(
                'AUTENTICACION',
                'Inicio de sesión exitoso (MFA verificado)',
                usuario=user,
                detalle='Verificación MFA vía código maestro de desarrollo.',
                request=request,
            )
            refresh = RefreshToken.for_user(user)
            perfil = getattr(user, 'perfil', None)
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': {
                    'id': user.id,
                    'username': user.username,
                    'email': user.email,
                    'first_name': user.first_name,
                    'last_name': user.last_name,
                    'rol': perfil.rol if perfil else 'ASISTENTE',
                }
            }, status=status.HTTP_200_OK)

        otp = OTPCode.objects.filter(user=user, usado=False).order_by('-creado_en').first()
        if not otp:
            registrar_log(
                'AUTENTICACION',
                'Verificación MFA fallida',
                usuario=user,
                detalle='No hay un OTP vigente para el usuario.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'No hay un código vigente. Inicia sesión nuevamente.'},
                            status=status.HTTP_400_BAD_REQUEST)

        if otp.expira_en <= timezone.now():
            otp.marcar_usado()
            registrar_log(
                'AUTENTICACION',
                'Verificación MFA fallida',
                usuario=user,
                detalle='El código OTP ha expirado.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'El código ha expirado. Solicita uno nuevo.'},
                            status=status.HTTP_400_BAD_REQUEST)

        if otp.intentos >= OTPCode.MAX_INTENTOS:
            otp.marcar_usado()
            registrar_log(
                'AUTENTICACION',
                'Verificación MFA fallida',
                usuario=user,
                detalle='Superado el máximo de intentos permitidos.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'Demasiados intentos fallidos. Inicia sesión nuevamente.'},
                            status=status.HTTP_400_BAD_REQUEST)

        if otp.codigo != codigo:
            otp.intentos += 1
            otp.save(update_fields=['intentos'])
            restantes = OTPCode.MAX_INTENTOS - otp.intentos
            registrar_log(
                'AUTENTICACION',
                'Verificación MFA fallida',
                usuario=user,
                detalle=f'Código incorrecto. Intentos restantes: {restantes}.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': f'Código incorrecto. Intentos restantes: {restantes}.'},
                            status=status.HTTP_400_BAD_REQUEST)

        # OTP válido → emitir tokens
        otp.marcar_usado()
        registrar_log(
            'AUTENTICACION',
            'Inicio de sesión exitoso (MFA verificado)',
            usuario=user,
            detalle='OTP validado correctamente; tokens JWT emitidos.',
            request=request,
        )
        refresh = RefreshToken.for_user(user)
        perfil = getattr(user, 'perfil', None)
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'rol': perfil.rol if perfil else 'ASISTENTE',
            }
        }, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """
    Cierre de sesión explícito. SimpleJWT no invalida tokens en servidor,
    por lo que el frontend debe descartar su par JWT; aquí solo dejamos
    constancia del evento en la bitácora de auditoría.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        registrar_log(
            'AUTENTICACION',
            'Cierre de sesión',
            usuario=request.user,
            detalle='Logout solicitado desde la aplicación.',
            request=request,
        )
        return Response({'message': 'Sesión cerrada correctamente.'}, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def usuario_actual_view(request):
    user = request.user
    perfil = getattr(user, 'perfil', None)
    return Response({
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'rol': perfil.rol if perfil else 'ASISTENTE'
    })

class ProductoViewSet(AuditoriaAccesoMixin, viewsets.ModelViewSet):
    modulo_auditoria = 'Insumos'
    queryset = Producto.objects.filter(activo=True)
    serializer_class = ProductoSerializer

class LoteViewSet(viewsets.ModelViewSet):
    serializer_class = LoteSerializer

    def get_queryset(self):
        qs = Lote.objects.select_related('producto', 'bloqueado_por__user').order_by('fecha_vencimiento', 'id')
        p = self.request.query_params
        if p.get('producto'):
            qs = qs.filter(producto_id=p.get('producto'))
        if p.get('utilizables') in ('1', 'true'):
            # Para selectores de consumo: excluye bloqueados, vencidos y sin saldo
            qs = qs.filter(cantidad_actual__gt=0, bloqueado=False, fecha_vencimiento__gte=timezone.localdate())
        if p.get('bloqueados') in ('1', 'true'):
            qs = qs.filter(bloqueado=True)
        return qs

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'trazabilidad', 'buscar'):
            return [IsAuthenticated()]
        return [IsAuthenticated(), EsGestorInventario()]

    def _perfil(self, request):
        return getattr(request.user, 'perfil', None)

    @action(detail=False, methods=['get'])
    def buscar(self, request):
        """Búsqueda rápida por número de lote o código de barras del producto (escáner)."""
        q = (request.query_params.get('q') or '').strip()
        if not q:
            return Response([])
        qs = Lote.objects.select_related('producto').filter(
            Q(numero_lote__icontains=q) | Q(producto__codigo_barras=q) | Q(producto__nombre__icontains=q)
        ).order_by('-cantidad_actual', 'fecha_vencimiento')[:20]
        return Response([{
            'id': l.id, 'numero_lote': l.numero_lote, 'producto_nombre': l.producto.nombre,
            'cantidad_actual': l.cantidad_actual, 'fecha_vencimiento': l.fecha_vencimiento,
            'bloqueado': l.bloqueado,
        } for l in qs])

    @action(detail=False, methods=['get'])
    def trazabilidad(self, request):
        """Origen, recepción, saldo, movimientos, consumos en kits, conteos e historial de un lote."""
        codigo = (request.query_params.get('codigo') or '').strip()
        lote_id = request.query_params.get('id')
        if lote_id:
            lotes = Lote.objects.filter(pk=lote_id)
        elif codigo:
            lotes = Lote.objects.filter(numero_lote__iexact=codigo)
        else:
            return Response({'error': 'Indica un código de lote.'}, status=status.HTTP_400_BAD_REQUEST)
        lotes = list(lotes.select_related('producto', 'producto__proveedor_habitual', 'orden_compra__proveedor', 'bloqueado_por__user'))
        if not lotes:
            return Response({'error': f'No existe un lote con código "{codigo}".'}, status=status.HTTP_404_NOT_FOUND)

        hoy = timezone.localdate()
        nombre = lambda perfil: (perfil.user.get_full_name() or perfil.user.username) if perfil else 'Sistema'
        resultado = []
        for l in lotes:
            movimientos = list(l.movimientos.select_related('usuario__user').order_by('fecha_hora'))
            recepciones = list(l.recepciones.select_related('recepcion__usuario__user', 'detalle'))
            oc = l.orden_compra
            consumos_kit = [
                {'fecha': m.fecha_hora, 'cantidad': m.cantidad, 'detalle': m.motivo_perdida, 'usuario': nombre(m.usuario)}
                for m in movimientos if m.tipo_movimiento == 'CONSUMO' and (m.motivo_perdida or '').lower().startswith('consumo de ')
            ]
            resultado.append({
                'id': l.id,
                'numero_lote': l.numero_lote,
                'producto': {'id': l.producto_id, 'nombre': l.producto.nombre, 'codigo_barras': l.producto.codigo_barras,
                             'unidad_medida': l.producto.unidad_medida},
                'origen': {
                    'tipo': 'orden_compra' if oc else 'ingreso_directo',
                    'orden_id': oc.id if oc else None,
                    'proveedor': oc.proveedor.nombre_fantasia if oc else (
                        l.producto.proveedor_habitual.nombre_fantasia if l.producto.proveedor_habitual_id else None),
                    'fecha_compra': l.fecha_compra,
                    'costo_unitario': float(l.costo_unitario),
                },
                'recepciones': [{
                    'recepcion_id': r.recepcion_id, 'fecha': r.recepcion.fecha, 'cantidad': r.cantidad,
                    'usuario': nombre(r.recepcion.usuario), 'orden_id': r.recepcion.orden_id,
                } for r in recepciones],
                'saldo': {'inicial': l.cantidad_inicial, 'actual': l.cantidad_actual},
                'fecha_vencimiento': l.fecha_vencimiento,
                'vencido': l.fecha_vencimiento < hoy,
                'dias_para_vencer': (l.fecha_vencimiento - hoy).days,
                'bloqueado': l.bloqueado,
                'motivo_bloqueo': l.motivo_bloqueo,
                'fecha_bloqueo': l.fecha_bloqueo,
                'bloqueado_por': nombre(l.bloqueado_por) if l.bloqueado_por_id else None,
                'movimientos': [{
                    'id': m.id, 'tipo': m.tipo_movimiento, 'tipo_display': m.get_tipo_movimiento_display(),
                    'cantidad': m.cantidad, 'fecha': m.fecha_hora, 'usuario': nombre(m.usuario), 'motivo': m.motivo_perdida,
                } for m in movimientos],
                'consumos_kit': consumos_kit,
                'conteos': ConteoFisicoSerializer(l.conteos.select_related('contado_por__user', 'revisado_por__user'), many=True).data,
                'historial': EventoLoteSerializer(l.eventos.select_related('usuario__user'), many=True).data,
            })
        return Response(resultado)

    def _accion_lote(self, request, pk, funcion, accion_log, **kwargs):
        perfil = self._perfil(request)
        if not perfil:
            return Response({'error': 'Tu usuario no tiene un perfil asociado.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            resultado = funcion(self.get_object().pk, perfil, request.data.get('motivo'), **kwargs)
        except servicios.ErrorNegocio as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        lote = resultado[0] if isinstance(resultado, tuple) else resultado
        registrar_log('INVENTARIO', f'{accion_log} lote {lote.numero_lote}', usuario=request.user,
                      detalle=f'{lote.producto.nombre}. Motivo: {request.data.get("motivo")}', request=request)
        return Response(LoteSerializer(lote).data)

    @action(detail=True, methods=['post'])
    def bloquear(self, request, pk=None):
        return self._accion_lote(request, pk, servicios.bloquear_lote, 'Bloqueo de', bloquear=True)

    @action(detail=True, methods=['post'])
    def desbloquear(self, request, pk=None):
        return self._accion_lote(request, pk, servicios.bloquear_lote, 'Desbloqueo de', bloquear=False)

    @action(detail=True, methods=['post'])
    def retirar(self, request, pk=None):
        return self._accion_lote(request, pk, servicios.retirar_lote, 'Retiro de')


class ConteoFisicoViewSet(viewsets.ReadOnlyModelViewSet):
    """Conteos físicos: registrar (bodega/admin) y aprobar o rechazar (solo administrador)."""
    serializer_class = ConteoFisicoSerializer

    def get_queryset(self):
        qs = ConteoFisico.objects.select_related('lote__producto', 'contado_por__user', 'revisado_por__user')
        estado = self.request.query_params.get('estado')
        if estado:
            qs = qs.filter(estado=estado)
        return qs

    def get_permissions(self):
        if self.action in ('aprobar', 'rechazar'):
            return [IsAuthenticated(), EsAdministrador()]
        return [IsAuthenticated(), EsGestorInventario()]

    def create(self, request):
        perfil = getattr(request.user, 'perfil', None)
        lote = Lote.objects.filter(pk=request.data.get('lote')).first()
        if not (perfil and lote):
            return Response({'error': 'Selecciona un lote válido.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            conteo = servicios.registrar_conteo(lote.pk, perfil, request.data.get('cantidad_contada'), request.data.get('motivo'))
        except servicios.ErrorNegocio as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        registrar_log('INVENTARIO', f'Conteo físico #{conteo.id} registrado', usuario=request.user,
                      detalle=f'Lote {lote.numero_lote}: sistema {conteo.cantidad_sistema}, contado {conteo.cantidad_contada} '
                              f'(diferencia {conteo.diferencia:+d}). Pendiente de aprobación.', request=request)
        return Response(self.get_serializer(conteo).data, status=status.HTTP_201_CREATED)

    def _revisar(self, request, aprobar):
        try:
            conteo, mov = servicios.revisar_conteo(self.get_object().pk, request.user.perfil, aprobar, request.data.get('comentario', ''))
        except servicios.ErrorNegocio as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        registrar_log('INVENTARIO', f'Conteo físico #{conteo.id} {"aprobado" if aprobar else "rechazado"}', usuario=request.user,
                      detalle=(f'Ajuste aplicado: {conteo.cantidad_ajustada:+d} u. en lote {conteo.lote.numero_lote}.' if aprobar
                               else f'Sin cambios de stock. {conteo.comentario_revision}'), request=request)
        return Response(self.get_serializer(conteo).data)

    @action(detail=True, methods=['post'])
    def aprobar(self, request, pk=None):
        return self._revisar(request, True)

    @action(detail=True, methods=['post'])
    def rechazar(self, request, pk=None):
        return self._revisar(request, False)

class CategoriaViewSet(viewsets.ModelViewSet):
    queryset = Categoria.objects.all()
    serializer_class = CategoriaSerializer

class ProveedorViewSet(AuditoriaAccesoMixin, viewsets.ModelViewSet):
    modulo_auditoria = 'Proveedores'
    queryset = Proveedor.objects.all()
    serializer_class = ProveedorSerializer

class MovimientoViewSet(viewsets.ModelViewSet):
    queryset = MovimientoInventario.objects.all().order_by('-fecha_hora')
    serializer_class = MovimientoInventarioSerializer

    def create(self, request, *args, **kwargs):
        lote_id = request.data.get('lote')
        tipo_movimiento = request.data.get('tipo_movimiento')
        cantidad = int(request.data.get('cantidad', 0))
        motivo_perdida = request.data.get('motivo_perdida', '')

        if cantidad <= 0:
            return Response({'error': 'La cantidad debe ser mayor a 0.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            try:
                lote = Lote.objects.select_for_update().get(id=lote_id)
            except Lote.DoesNotExist:
                return Response({'error': 'El lote especificado no existe.'}, status=status.HTTP_404_NOT_FOUND)

            perfil_usuario = getattr(request.user, 'perfil', None) or PerfilUsuario.objects.first()

            if not perfil_usuario:
                user_def, _ = User.objects.get_or_create(
                    username='sistema_maro', 
                    defaults={'first_name': 'Sistema', 'last_name': 'Maró'}
                )
                perfil_usuario, _ = PerfilUsuario.objects.get_or_create(
                    user=user_def,
                    defaults={'rol': 'ADMINISTRADOR'}
                )

            if lote.bloqueado and tipo_movimiento in ['CONSUMO', 'TRASLADO']:
                registrar_log('INVENTARIO', f'Consumo rechazado: lote {lote.numero_lote} bloqueado', usuario=request.user,
                              detalle=f'Motivo del bloqueo: {lote.motivo_bloqueo}', resultado='ERROR', request=request)
                return Response({
                    'error': f'El lote {lote.numero_lote} está bloqueado ({lote.motivo_bloqueo}). No se puede consumir.'
                }, status=status.HTTP_400_BAD_REQUEST)

            if tipo_movimiento in ['CONSUMO', 'MERMA_PERDIDA', 'MERMA_VENCIMIENTO']:
                if lote.cantidad_actual < cantidad:
                    return Response({
                        'error': f'Stock insuficiente en lote {lote.numero_lote}. Disponible: {lote.cantidad_actual}'
                    }, status=status.HTTP_400_BAD_REQUEST)

                lote.cantidad_actual -= cantidad
                if lote.cantidad_actual == 0:
                    lote.agotado = True
                    lote.fecha_agotado = timezone.now()

            elif tipo_movimiento in ['ENTRADA', 'AJUSTE']:
                lote.cantidad_actual += cantidad
                if lote.cantidad_actual > 0:
                    lote.agotado = False
                    lote.fecha_agotado = None

            lote.save()

            movimiento = MovimientoInventario.objects.create(
                lote=lote,
                usuario=perfil_usuario,
                tipo_movimiento=tipo_movimiento,
                cantidad=cantidad,
                motivo_perdida=motivo_perdida
            )

            serializer = self.get_serializer(movimiento)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

class OrdenCompraViewSet(AuditoriaAccesoMixin, viewsets.ModelViewSet):
    modulo_auditoria = 'Órdenes de Compra'
    serializer_class = OrdenCompraSerializer
    http_method_names = ['get', 'post', 'head', 'options']  # las órdenes cambian solo vía acciones

    def get_queryset(self):
        return (
            OrdenCompra.objects.all().order_by('-fecha_creacion')
            .select_related('proveedor', 'creado_por__user')
            .prefetch_related('detalles__producto', 'lotes__producto')
        )

    def get_permissions(self):
        if self.action in ('list', 'retrieve', 'recepciones'):
            return [IsAuthenticated()]
        return [IsAuthenticated(), EsGestorInventario()]

    def create(self, request, *args, **kwargs):
        return self.crear_manual(request)

    def _perfil(self, request):
        perfil = getattr(request.user, 'perfil', None)
        if not perfil:
            raise servicios.ErrorNegocio('Tu usuario no tiene un perfil asociado.')
        return perfil

    @action(detail=False, methods=['post'], url_path='generar-sugerencias')
    def generar_sugerencias(self, request):
        """
        Agrupa por proveedor los insumos críticos cuyo stock + lo ya pedido
        no alcanza el mínimo, y crea un borrador por proveedor.
        """
        try:
            perfil = self._perfil(request)
        except servicios.ErrorNegocio as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        por_proveedor, sin_proveedor = {}, []
        for c in servicios.detalle_criticos():
            if c['cubierto_por_pedidos'] or c['cantidad_sugerida'] <= 0:
                continue
            if not c['proveedor_id']:
                sin_proveedor.append(c['nombre'])
                continue
            por_proveedor.setdefault(c['proveedor_id'], []).append(c)

        if not por_proveedor:
            msg = 'No hay insumos críticos sin pedido pendiente.'
            if sin_proveedor:
                msg += f' Sin proveedor habitual: {", ".join(sin_proveedor)}.'
            return Response({'error': msg}, status=status.HTTP_400_BAD_REQUEST)

        creadas = []
        with transaction.atomic():
            for prov_id, items in por_proveedor.items():
                orden = servicios.crear_orden(
                    Proveedor.objects.get(pk=prov_id), perfil,
                    [(Producto.objects.get(pk=c['id']), c['cantidad_sugerida'], Decimal(str(c['costo_sugerido']))) for c in items],
                )
                creadas.append(orden.id)
        registrar_log('INVENTARIO', 'Sugerencia automática de compra', usuario=request.user,
                      detalle=f'Órdenes borrador creadas: {creadas}.', request=request)
        data = self.get_serializer(self.get_queryset().filter(id__in=creadas), many=True).data
        return Response(data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'], url_path='crear-manual')
    def crear_manual(self, request):
        """Crea un borrador: {proveedor, items: [{producto, cantidad, costo_unitario}]}."""
        proveedor = Proveedor.objects.filter(pk=request.data.get('proveedor')).first()
        if not proveedor:
            return Response({'error': 'Selecciona un proveedor válido.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            items = servicios.validar_items(request.data.get('items') or [])
            orden = servicios.crear_orden(proveedor, self._perfil(request), items)
        except servicios.ErrorNegocio as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        total = sum(c * k for _, c, k in items)
        registrar_log(
            'INVENTARIO', f'Orden de compra manual #{orden.id} creada', usuario=request.user,
            detalle=f'Proveedor: {proveedor.nombre_fantasia}; ítems: {len(items)}; total estimado: ${total:,.0f}.',
            request=request,
        )
        return Response(self.get_serializer(self.get_queryset().get(pk=orden.pk)).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='lineas')
    def completar_lineas(self, request, pk=None):
        """'Completar orden': reemplaza las líneas de un borrador."""
        orden = self.get_object()
        try:
            items = servicios.validar_items(request.data.get('items') or [])
            servicios.reemplazar_lineas(orden, items)
        except servicios.ErrorNegocio as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        registrar_log('INVENTARIO', f'Orden de compra #{orden.id} completada', usuario=request.user,
                      detalle=f'Líneas registradas: {len(items)}.', request=request)
        return Response(self.get_serializer(self.get_queryset().get(pk=orden.pk)).data)

    @action(detail=True, methods=['post'])
    def cambiar_estado(self, request, pk=None):
        nuevo_estado = request.data.get('estado')
        if nuevo_estado == 'recibida':
            return Response({'error': 'Registra la recepción por línea con la acción "Recibir".'},
                            status=status.HTTP_400_BAD_REQUEST)
        if nuevo_estado not in ('enviada', 'cancelada'):
            return Response({'error': 'Estado inválido.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            orden = OrdenCompra.objects.select_for_update().get(pk=self.get_object().pk)
            try:
                if nuevo_estado == 'enviada':
                    servicios.validar_envio(orden)
                elif orden.estado not in ('borrador', 'enviada', 'parcial'):
                    raise servicios.ErrorNegocio('Esta orden ya no se puede cancelar.')
            except servicios.ErrorNegocio as e:
                registrar_log('INVENTARIO', f'Cambio de estado rechazado OC #{orden.id}', usuario=request.user,
                              detalle=f'{orden.estado} → {nuevo_estado}: {e}', resultado='ERROR', request=request)
                return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
            anterior = orden.estado
            orden.estado = nuevo_estado
            orden.save(update_fields=['estado'])

        if nuevo_estado == 'enviada':
            items = "".join(
                f" - {d.producto.nombre}: {d.cantidad} unidades\n" for d in orden.lineas_validas().select_related('producto')
            )
            try:
                send_mail(
                    f"[SIMULACIÓN] Nueva Orden de Compra #{orden.id} - Clínica Dental",
                    f"Estimado Proveedor ({orden.proveedor.nombre_fantasia}),\n"
                    f"Se ha generado la Orden de Compra #{orden.id}.\n\n"
                    f"Fecha de emisión: {orden.fecha_creacion.strftime('%d/%m/%Y %H:%M')}\n"
                    f"Insumos solicitados:\n{items}\n"
                    "Atentamente,\nSistema de Gestión e Inventario Clínico MARO",
                    getattr(settings, 'DEFAULT_FROM_EMAIL', None) or 'no-reply@maroclinica.cl',
                    ["alonsorodriguezcaceres@gmail.com"],
                    fail_silently=True,
                )
            except Exception:  # el correo nunca debe impedir el cambio de estado
                pass

        registrar_log('INVENTARIO', f'Orden de compra #{orden.id}: {anterior} → {nuevo_estado}',
                      usuario=request.user, detalle=f'Proveedor: {orden.proveedor.nombre_fantasia}.', request=request)
        return Response(self.get_serializer(self.get_queryset().get(pk=orden.pk)).data)

    @action(detail=True, methods=['post'])
    def recibir(self, request, pk=None):
        """
        Recepción parcial por línea:
        {clave, observacion?, lineas: [{detalle, cantidad, numero_lote, fecha_vencimiento, costo_unitario}]}
        La misma ``clave`` (doble clic / reintento) no ingresa stock dos veces.
        """
        orden = self.get_object()
        try:
            recepcion, creada = servicios.recibir_orden(
                orden.pk, self._perfil(request), request.data.get('clave'),
                request.data.get('lineas'), request.data.get('observacion', ''),
            )
        except servicios.ErrorNegocio as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        if creada:
            resumen = '; '.join(
                f'{l.detalle.producto.nombre}: {l.cantidad} u. (lote {l.lote.numero_lote})'
                for l in recepcion.lineas.select_related('detalle__producto', 'lote')
            )
            orden.refresh_from_db()
            registrar_log('INVENTARIO', f'Recepción de OC #{orden.id} ({orden.get_estado_display().lower()})',
                          usuario=request.user, detalle=resumen, request=request)
        data = self.get_serializer(self.get_queryset().get(pk=orden.pk)).data
        data['recepcion_id'] = recepcion.id
        data['recepcion_duplicada'] = not creada
        return Response(data, status=status.HTTP_201_CREATED if creada else status.HTTP_200_OK)

    @action(detail=True, methods=['get'])
    def recepciones(self, request, pk=None):
        orden = self.get_object()
        return Response([{
            'id': r.id,
            'fecha': r.fecha,
            'usuario': r.usuario.user.get_full_name() or r.usuario.user.username,
            'observacion': r.observacion,
            'lineas': [{
                'producto': l.detalle.producto.nombre, 'cantidad': l.cantidad,
                'lote_id': l.lote_id, 'numero_lote': l.lote.numero_lote,
                'fecha_vencimiento': l.lote.fecha_vencimiento,
            } for l in r.lineas.select_related('detalle__producto', 'lote')],
        } for r in orden.recepciones.select_related('usuario__user')])

class AlertaViewSet(viewsets.ViewSet):
    def _obtener_ids_stock_critico(self):
        productos = Producto.objects.filter(activo=True)
        criticos_ids = []
        for p in productos:
            total_stock = p.lotes.aggregate(total=Coalesce(Sum('cantidad_actual'), 0))['total']
            if total_stock <= p.stock_minimo:
                criticos_ids.append(p.id)
        return criticos_ids

    @action(detail=False, methods=['get'])
    def criticos(self, request):
        """Insumos bajo mínimo: cuánto falta y qué órdenes pendientes ya los cubren."""
        return Response(servicios.detalle_criticos())

    @action(detail=False, methods=['get'], url_path='stock-critico')
    def stock_critico(self, request):
        ids = self._obtener_ids_stock_critico()
        productos = Producto.objects.filter(id__in=ids)
        serializer = ProductoSerializer(productos, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def vencimientos(self, request):
        hoy = timezone.now().date()
        limite = hoy + timezone.timedelta(days=30)
        lotes = Lote.objects.filter(fecha_vencimiento__gte=hoy, fecha_vencimiento__lte=limite)
        serializer = LoteSerializer(lotes, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def resumen(self, request):
        hoy = timezone.now().date()
        limite = hoy + timezone.timedelta(days=30)

        # --- Stock crítico: productos cuyo stock total <= stock_minimo ---
        ids_criticos = self._obtener_ids_stock_critico()
        productos_criticos = Producto.objects.filter(id__in=ids_criticos).select_related(
            'categoria', 'proveedor_habitual'
        )
        detalle_criticos = AlertaStockCriticoSerializer(productos_criticos, many=True).data

        # --- Próximos a vencer: lotes con stock > 0 que expiran en <= 30 días ---
        lotes_por_vencer = Lote.objects.filter(
            fecha_vencimiento__gte=hoy,
            fecha_vencimiento__lte=limite,
            cantidad_actual__gt=0,
            agotado=False,
        ).select_related('producto', 'producto__categoria', 'producto__proveedor_habitual').order_by('fecha_vencimiento')
        detalle_vencimientos = AlertaVencimientoSerializer(lotes_por_vencer, many=True).data

        # --- Lotes ya vencidos pero con stock (alerta adicional) ---
        lotes_vencidos = Lote.objects.filter(
            fecha_vencimiento__lt=hoy,
            cantidad_actual__gt=0,
            agotado=False,
        ).select_related('producto', 'producto__categoria', 'producto__proveedor_habitual').order_by('fecha_vencimiento')
        detalle_vencidos = AlertaVencimientoSerializer(lotes_vencidos, many=True).data

        return Response({
            "stock_critico": len(detalle_criticos),
            "por_vencer": len(detalle_vencimientos),
            "vencidos": len(detalle_vencidos),
            "total_alertas": len(detalle_criticos) + len(detalle_vencimientos) + len(detalle_vencidos),
            "detalle_stock_critico": detalle_criticos,
            "detalle_por_vencer": detalle_vencimientos,
            "detalle_vencidos": detalle_vencidos,
        })

class ReportesViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'], url_path='financiero')
    def financiero(self, request):
        lotes_activos = Lote.objects.filter(cantidad_actual__gt=0)
        capital_total = sum(lote.cantidad_actual * float(lote.costo_unitario) for lote in lotes_activos)

        movs_mermas = MovimientoInventario.objects.filter(
            tipo_movimiento__in=['MERMA_PERDIDA', 'MERMA_VENCIMIENTO']
        )
        total_mermas_costo = sum(m.cantidad * float(m.lote.costo_unitario) for m in movs_mermas)

        return Response({
            'capital_inmovilizado': capital_total,
            'perdida_mermas': total_mermas_costo,
            'total_lotes_activos': lotes_activos.count()
        })

    @action(detail=False, methods=['get'], url_path='rotacion')
    def rotacion(self, request):
        movs = MovimientoInventario.objects.filter(tipo_movimiento='CONSUMO')
        rotacion_dict = {}

        for m in movs:
            prod_nombre = m.lote.producto.nombre
            rotacion_dict[prod_nombre] = rotacion_dict.get(prod_nombre, 0) + m.cantidad

        ranking = [{'producto': k, 'total_consumido': v} for k, v in rotacion_dict.items()]
        ranking = sorted(ranking, key=lambda x: x['total_consumido'], reverse=True)[:5]

        return Response(ranking)

class BIViewSet(viewsets.ViewSet):
    """
    Endpoints de Business Intelligence: cotización del dólar y evolución
    temporal del inventario (consumos, mermas, entradas) en cantidad y dinero.
    """
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'], url_path='dolar')
    def dolar(self, request):
        return Response(obtener_dolar_clp())

    @action(detail=False, methods=['get'], url_path='evolucion')
    def evolucion(self, request):
        """
        Devuelve series mensuales de los últimos 6 meses:
          - consumos: cantidad y valor $
          - mermas: cantidad y valor $
          - entradas: cantidad y valor $
          - inventario_por_categoria: valor actual por categoría
        """
        hoy = timezone.now().date()
        # Primer día del mes hace 5 meses (para cubrir 6 meses incluyendo el actual)
        inicio = (hoy.replace(day=1) - timezone.timedelta(days=1))
        for _ in range(5):
            inicio = (inicio.replace(day=1) - timezone.timedelta(days=1))
        inicio = inicio.replace(day=1)

        # Etiquetas de meses (YYYY-MM)
        etiquetas = []
        cursor = inicio
        while cursor <= hoy:
            etiquetas.append(cursor.strftime('%Y-%m'))
            # avanzar al primer día del siguiente mes
            if cursor.month == 12:
                cursor = cursor.replace(year=cursor.year + 1, month=1, day=1)
            else:
                cursor = cursor.replace(month=cursor.month + 1, day=1)

        def _serie_por_tipo(tipos):
            movs = MovimientoInventario.objects.filter(
                tipo_movimiento__in=tipos,
                fecha_hora__date__gte=inicio,
            ).select_related('lote')
            cantidades = {m: 0 for m in etiquetas}
            valores = {m: 0.0 for m in etiquetas}
            for mov in movs:
                clave = mov.fecha_hora.strftime('%Y-%m')
                if clave not in cantidades:
                    continue
                cantidades[clave] += mov.cantidad
                valores[clave] += mov.cantidad * float(mov.lote.costo_unitario or 0)
            return {
                'cantidades': [cantidades[m] for m in etiquetas],
                'valores': [round(valores[m], 2) for m in etiquetas],
            }

        consumos = _serie_por_tipo(['CONSUMO'])
        mermas = _serie_por_tipo(['MERMA_PERDIDA', 'MERMA_VENCIMIENTO'])
        entradas = _serie_por_tipo(['ENTRADA', 'AJUSTE'])

        # Valor actual del inventario por categoría
        por_categoria = {}
        for lote in Lote.objects.filter(cantidad_actual__gt=0).select_related('producto', 'producto__categoria'):
            cat = lote.producto.categoria.nombre if lote.producto.categoria else 'Sin categoría'
            por_categoria[cat] = por_categoria.get(cat, 0.0) + lote.cantidad_actual * float(lote.costo_unitario or 0)

        inventario_por_categoria = [
            {'categoria': k, 'valor': round(v, 2)}
            for k, v in sorted(por_categoria.items(), key=lambda x: x[1], reverse=True)
        ]

        return Response({
            'etiquetas': etiquetas,
            'consumos': consumos,
            'mermas': mermas,
            'entradas': entradas,
            'inventario_por_categoria': inventario_por_categoria,
        })


class CargaMasivaViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    @action(detail=False, methods=['post'], url_path='importar-excel')
    def importar_excel(self, request):
        file_obj = request.FILES.get('file')
        if not file_obj:
            return Response({'error': 'No se adjuntó ningún archivo.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            df = pd.read_excel(file_obj)
            # Columnas esperadas: Nombre, Categoria, StockMinimo, Lote, FechaVencimiento, CostoUnitario, CantidadInicial
            registrados = 0

            for _, row in df.iterrows():
                nombre_prod = str(row.get('Nombre', '')).strip()
                cat_nombre = str(row.get('Categoria', 'General')).strip()
                stock_min = int(row.get('StockMinimo', 5))

                num_lote = str(row.get('Lote', '')).strip()
                f_venc = row.get('FechaVencimiento')
                costo = float(row.get('CostoUnitario', 0))
                cant = int(row.get('CantidadInicial', 0))

                if not nombre_prod or not num_lote:
                    continue

                categoria, _ = Categoria.objects.get_or_create(nombre=cat_nombre)
                producto, _ = Producto.objects.get_or_create(
                    nombre=nombre_prod,
                    defaults={'categoria': categoria, 'stock_minimo': stock_min, 'activo': True}
                )

                Lote.objects.create(
                    producto=producto,
                    numero_lote=num_lote,
                    fecha_compra=timezone.now().date(),
                    fecha_vencimiento=pd.to_datetime(f_venc).date() if pd.notnull(f_venc) else timezone.now().date() + timezone.timedelta(days=365),
                    costo_unitario=costo,
                    cantidad_inicial=cant,
                    cantidad_actual=cant,
                    agotado=(cant == 0)
                )
                registrados += 1

            return Response({'message': f'Se importaron {registrados} registros correctamente.'}, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({'error': f'Error al procesar archivo: {str(e)}'}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'], url_path='exportar-inventario')
    def exportar_inventario(self, request):
        lotes = (
            Lote.objects.select_related('producto', 'producto__categoria')
            .order_by('producto__nombre', 'fecha_vencimiento')
        )
        hoy = timezone.localdate()
        limite = hoy + timezone.timedelta(days=30)

        def estado_lote(l):
            if l.agotado or l.cantidad_actual <= 0:
                return 'Agotado'
            if l.fecha_vencimiento and l.fecha_vencimiento < hoy:
                return 'Vencido'
            if l.fecha_vencimiento and l.fecha_vencimiento <= limite:
                return 'Por vencer'
            return 'Vigente'

        columnas = [
            Columna('ID Lote', 9, 'centro'),
            Columna('Producto', 38),
            Columna('Categoría', 22),
            Columna('N° Lote', 16, 'centro'),
            Columna('Cantidad Inicial', 12, 'entero', total=True),
            Columna('Cantidad Actual', 12, 'entero', total=True),
            Columna('Costo Unitario', 14, 'moneda'),
            Columna('Valor en Stock', 16, 'moneda', total=True),
            Columna('Fecha Vencimiento', 14, 'fecha'),
            Columna('Estado', 13, 'centro', resaltar=lambda v: {
                'Vigente': 'ok', 'Por vencer': 'aviso', 'Vencido': 'alerta', 'Agotado': 'alerta',
            }.get(v)),
        ]
        filas = [[
            l.id,
            l.producto.nombre,
            l.producto.categoria.nombre if l.producto.categoria else 'Sin categoría',
            l.numero_lote,
            l.cantidad_inicial,
            l.cantidad_actual,
            float(l.costo_unitario or 0),
            float(l.costo_unitario or 0) * l.cantidad_actual,
            a_fecha(l.fecha_vencimiento),
            estado_lote(l),
        ] for l in lotes]

        wb = construir_libro(
            'Reporte de Inventario · Stock por Lote',
            columnas, filas,
            hoja='Stock Actual',
            subtitulo=f'{len(filas)} lotes registrados',
            usuario=request.user,
        )
        registrar_log(
            'INVENTARIO', 'Exportación de inventario a Excel', usuario=request.user,
            detalle=f'Lotes exportados: {len(filas)}.', request=request,
        )
        return respuesta_excel(wb, f'inventario_clinica_maro_{hoy.strftime("%Y%m%d")}.xlsx')

class AuditoriaPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 200


class AuditoriaViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Bitácora de auditoría del sistema. Solo lectura (sin create/update/destroy).
    Soporta filtros: search, categoria, resultado, usuario, accion, desde, hasta.
    """
    serializer_class = RegistroAuditoriaSerializer
    # Listado, resumen y exportación: solo ADMINISTRADOR
    permission_classes = [IsAuthenticated, EsAdministrador]
    pagination_class = AuditoriaPagination

    def get_queryset(self):
        qs = RegistroAuditoria.objects.select_related('usuario', 'usuario__perfil')

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(
                Q(accion__icontains=search)
                | Q(detalle__icontains=search)
                | Q(usuario__username__icontains=search)
                | Q(usuario__first_name__icontains=search)
                | Q(usuario__last_name__icontains=search)
                | Q(ip__icontains=search)
            )

        categoria = self.request.query_params.get('categoria')
        if categoria:
            qs = qs.filter(categoria=categoria)

        usuario_id = self.request.query_params.get('usuario')
        if usuario_id:
            qs = qs.filter(usuario_id=usuario_id)

        if self.request.query_params.get('grupo') == 'inventario_compras':
            # "Cambios de inventario y compras": todo lo que altera stock u órdenes
            qs = qs.filter(categoria='INVENTARIO').exclude(accion__istartswith='Acceso al módulo')

        accion = self.request.query_params.get('accion')
        if accion:
            qs = qs.filter(accion__icontains=accion)

        resultado = self.request.query_params.get('resultado')
        if resultado:
            qs = qs.filter(resultado=resultado)

        desde = self.request.query_params.get('desde')
        if desde:
            qs = qs.filter(fecha_hora__date__gte=desde)

        hasta = self.request.query_params.get('hasta')
        if hasta:
            qs = qs.filter(fecha_hora__date__lte=hasta)

        return qs

    @action(detail=False, methods=['get'], url_path='exportar')
    def exportar(self, request):
        qs = self.get_queryset()
        registrar_log(
            'MONITOREO',
            'Exportación de auditoría',
            usuario=request.user,
            detalle=f'Registros exportados a Excel: {qs.count()}.',
            request=request,
        )
        columnas = [
            Columna('Fecha y Hora', 20, 'fecha_hora'),
            Columna('Categoría', 16, 'centro'),
            Columna('Acción', 40),
            Columna('Usuario', 24),
            Columna('Rol', 16, 'centro'),
            Columna('Detalle', 70),
            Columna('Resultado', 11, 'centro', resaltar=lambda v: 'alerta' if v == 'Error' else 'ok'),
            Columna('IP', 16, 'centro'),
        ]
        filas = [[
            r.fecha_hora,
            r.get_categoria_display(),
            r.accion,
            (r.usuario.get_full_name() or r.usuario.username) if r.usuario else 'Sistema',
            getattr(getattr(r.usuario, 'perfil', None), 'rol', 'N/A') if r.usuario else 'N/A',
            r.detalle or '',
            r.get_resultado_display(),
            r.ip or '',
        ] for r in qs]

        p = request.query_params
        alcance = []
        if p.get('desde') or p.get('hasta'):
            alcance.append(f"Período: {p.get('desde') or 'inicio'} a {p.get('hasta') or 'hoy'}")
        if p.get('categoria'):
            alcance.append(f"Categoría: {p.get('categoria').title()}")
        if p.get('resultado'):
            alcance.append(f"Resultado: {p.get('resultado').title()}")
        alcance.append(f'{len(filas)} registros')

        wb = construir_libro(
            'Bitácora de Auditoría del Sistema', columnas, filas,
            hoja='Auditoría', subtitulo=' · '.join(alcance), usuario=request.user,
        )
        return respuesta_excel(wb, f'auditoria_clinica_maro_{timezone.localdate().strftime("%Y%m%d")}.xlsx')

    @action(detail=False, methods=['get'], url_path='resumen')
    def resumen(self, request):
        """
        Indicadores de monitoreo sobre los mismos filtros del listado:
        totales, actividad por usuario, serie diaria y distribución por categoría.
        """
        qs = self.get_queryset()

        totales = qs.aggregate(
            eventos=Count('id'),
            errores=Count('id', filter=Q(resultado='ERROR')),
            usuarios=Count('usuario', distinct=True),
            logins_ok=Count('id', filter=Q(
                categoria='AUTENTICACION', resultado='EXITO', accion__istartswith='Inicio de sesión exitoso')),
            # Solo intentos de ingreso (contraseña u OTP de login), no la recuperación de contraseña
            logins_error=Count('id', filter=Q(categoria='AUTENTICACION', resultado='ERROR') & (
                Q(accion__istartswith='Inicio de sesión fallido') | Q(accion__istartswith='Verificación MFA fallida'))),
            cambios_inventario=Count('id', filter=Q(categoria='INVENTARIO')),
        )

        por_usuario = []
        agregados = (
            qs.values('usuario')
            .annotate(total=Count('id'), errores=Count('id', filter=Q(resultado='ERROR')), ultima=Max('fecha_hora'))
            .order_by('-ultima')[:25]
        )
        usuarios = {
            u.id: u for u in User.objects.filter(id__in=[a['usuario'] for a in agregados if a['usuario']])
            .select_related('perfil')
        }
        for a in agregados:
            u = usuarios.get(a['usuario'])
            ultimo = qs.filter(usuario=a['usuario']).order_by('-fecha_hora').values('accion', 'ip').first() or {}
            por_usuario.append({
                'usuario_id': a['usuario'],
                'nombre': (u.get_full_name() or u.username) if u else 'Sistema',
                'username': u.username if u else 'sistema',
                'rol': getattr(getattr(u, 'perfil', None), 'rol', 'N/A') if u else 'SISTEMA',
                'total': a['total'],
                'errores': a['errores'],
                'ultima_actividad': a['ultima'],
                'ultima_accion': ultimo.get('accion'),
                'ultima_ip': ultimo.get('ip'),
            })

        # Serie diaria (por defecto últimos 14 días si no hay rango)
        hoy = timezone.localdate()
        desde = request.query_params.get('desde')
        hasta = request.query_params.get('hasta')
        try:
            f_hasta = datetime.date.fromisoformat(hasta) if hasta else hoy
            f_desde = datetime.date.fromisoformat(desde) if desde else f_hasta - datetime.timedelta(days=13)
        except ValueError:
            f_hasta, f_desde = hoy, hoy - datetime.timedelta(days=13)
        if (f_hasta - f_desde).days > 90:
            f_desde = f_hasta - datetime.timedelta(days=90)

        diarios = {
            r['dia']: r for r in qs.filter(fecha_hora__date__gte=f_desde, fecha_hora__date__lte=f_hasta)
            .annotate(dia=TruncDate('fecha_hora'))
            .values('dia')
            .annotate(exito=Count('id', filter=Q(resultado='EXITO')), error=Count('id', filter=Q(resultado='ERROR')))
        }
        serie = []
        d = f_desde
        while d <= f_hasta:
            r = diarios.get(d, {})
            serie.append({'fecha': d.isoformat(), 'exito': r.get('exito', 0), 'error': r.get('error', 0)})
            d += datetime.timedelta(days=1)

        por_categoria = list(qs.values('categoria').annotate(total=Count('id')).order_by('-total'))

        return Response({
            'totales': totales,
            'por_usuario': por_usuario,
            'serie_diaria': serie,
            'por_categoria': por_categoria,
        })


class KitDetalleViewSet(viewsets.ModelViewSet):
    """
    CRUD de insumos (KitDetalle) anidado bajo un KitProcedimiento.
    Filtra automáticamente por el kit_id recibido en la URL.
    """
    serializer_class = KitDetalleSerializer

    def get_queryset(self):
        kit_id = self.kwargs.get('kit_id')
        return KitDetalle.objects.filter(kit_id=kit_id)

    def perform_create(self, serializer):
        kit_id = self.kwargs.get('kit_id')
        try:
            kit = KitProcedimiento.objects.get(id=kit_id)
        except KitProcedimiento.DoesNotExist:
            raise NotFound(f'El kit con id {kit_id} no existe.')
        serializer.save(kit=kit)


class KitProcedimientoViewSet(AuditoriaAccesoMixin, viewsets.ModelViewSet):
    modulo_auditoria = 'Kits Quirúrgicos'
    queryset = KitProcedimiento.objects.all().order_by('nombre')
    serializer_class = KitProcedimientoSerializer

    @action(detail=True, methods=['get'])
    def disponibilidad(self, request, pk=None):
        """Kits completos posibles, insumo limitante y faltantes para ?cantidad=N."""
        try:
            cantidad = max(1, min(int(request.query_params.get('cantidad', 1)), 1000))
        except ValueError:
            cantidad = 1
        return Response(servicios.disponibilidad_kit(self.get_object(), cantidad))

    @action(detail=True, methods=['post'], url_path='generar-borrador',
            permission_classes=[IsAuthenticated, EsGestorInventario])
    def generar_borrador(self, request, pk=None):
        """
        Lleva a borradores de compra los faltantes netos (ya descontado lo pedido)
        para preparar ``cantidad`` kits. Un borrador por proveedor; los insumos sin
        proveedor habitual usan ``proveedor`` si se envía.
        """
        kit = self.get_object()
        perfil = getattr(request.user, 'perfil', None)
        try:
            cantidad = max(1, min(int(request.data.get('cantidad', 1)), 1000))
        except (TypeError, ValueError):
            return Response({'error': 'Cantidad inválida.'}, status=status.HTTP_400_BAD_REQUEST)
        disp = servicios.disponibilidad_kit(kit, cantidad)
        faltantes = [f for f in disp['insumos'] if f['faltante_neto'] > 0]
        if not faltantes:
            return Response({'error': 'No hay faltantes netos: el stock y lo ya pedido alcanzan.'}, status=status.HTTP_400_BAD_REQUEST)
        prov_defecto = Proveedor.objects.filter(pk=request.data.get('proveedor')).first() if request.data.get('proveedor') else None
        sin_prov = [f['producto_nombre'] for f in faltantes if not f['proveedor_id'] and not prov_defecto]
        if sin_prov:
            return Response({'error': f'Elige un proveedor para: {", ".join(sin_prov)}.', 'sin_proveedor': sin_prov},
                            status=status.HTTP_400_BAD_REQUEST)
        grupos = {}
        for f in faltantes:
            grupos.setdefault(f['proveedor_id'] or prov_defecto.id, []).append(f)
        creadas = []
        with transaction.atomic():
            for prov_id, items in grupos.items():
                orden = servicios.crear_orden(Proveedor.objects.get(pk=prov_id), perfil, [
                    (Producto.objects.get(pk=f['producto_id']), f['faltante_neto'],
                     servicios.ultimo_costo(Producto.objects.get(pk=f['producto_id']))) for f in items
                ])
                creadas.append(orden.id)
        registrar_log('INVENTARIO', f'Borrador de compra desde kit "{kit.nombre}"', usuario=request.user,
                      detalle=f'Para {cantidad} kit(s). Órdenes creadas: {creadas}.', request=request)
        return Response({'ordenes': creadas, 'disponibilidad': servicios.disponibilidad_kit(kit, cantidad)},
                        status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'], url_path='consumir')
    def consumir_kit(self, request, pk=None):
        kit = self.get_object()
        perfil_usuario = getattr(request.user, 'perfil', None) or PerfilUsuario.objects.first()
        motivo = request.data.get('motivo_perdida', f"Consumo de {kit.nombre} en Box")
        
        movimientos_registrados = []
        
        try:
            with transaction.atomic():
                # Iteramos sobre cada insumo que compone el kit
                for detalle in kit.insumos.all():
                    cantidad_restante_por_descontar = detalle.cantidad_necesaria
                    
                    # Buscamos los lotes del producto que tengan stock, ordenados por fecha_vencimiento (FEFO)
                    # FEFO solo sobre lotes utilizables: excluye bloqueados y vencidos
                    lotes_disponibles = servicios.lotes_utilizables([detalle.producto_id], para_actualizar=True)

                    for lote in lotes_disponibles:
                        if cantidad_restante_por_descontar == 0:
                            break
                            
                        # Calculamos cuánto podemos descontar de este lote
                        descuento = min(cantidad_restante_por_descontar, lote.cantidad_actual)
                        lote.cantidad_actual -= descuento
                        cantidad_restante_por_descontar -= descuento
                        
                        if lote.cantidad_actual == 0:
                            lote.agotado = True
                            lote.fecha_agotado = timezone.now()
                        lote.save()

                        # Registramos el movimiento individual
                        mov = MovimientoInventario.objects.create(
                            lote=lote,
                            usuario=perfil_usuario,
                            tipo_movimiento='CONSUMO',
                            cantidad=descuento,
                            motivo_perdida=motivo
                        )
                        movimientos_registrados.append(mov.id)

                    # Si después de revisar todos los lotes aún falta cantidad por descontar, quebramos la transacción
                    if cantidad_restante_por_descontar > 0:
                        raise ValueError(f"Stock insuficiente para el insumo '{detalle.producto.nombre}'. Faltan {cantidad_restante_por_descontar} unidades.")

            return Response({
                'message': f'Se consumió exitosamente 1 {kit.nombre}.',
                'movimientos_generados': movimientos_registrados
            }, status=status.HTTP_201_CREATED)

        except ValueError as e:
            # transaction.atomic() revertirá todos los cambios hechos en los lotes
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# ---------------------------------------------------------------------------
# PERMISOS ESPECÍFICOS DE ADMINISTRACIÓN
# ---------------------------------------------------------------------------
# EsAdministrador se movió a inventario/permisos.py


# ---------------------------------------------------------------------------
# RECUPERACIÓN DE CONTRASEÑA (Etapa 4.2)
# ---------------------------------------------------------------------------
class RecuperarSolicitarView(APIView):
    """
    Paso 1: recibe un email, genera un OTP y lo envía por correo.

    Rate limiting por IP (5/hora). Respuesta SIEMPRE genérica para no filtrar
    la existencia de cuentas (anti-enumeración).
    """
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'recuperar_solicitar'

    def post(self, request):
        serializer = RecuperarSolicitarSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email'].strip()

        usuario = User.objects.filter(email__iexact=email, is_active=True).first()
        if usuario:
            otp = OTPCode.generar_para(usuario)
            enviado = enviar_otp_recuperacion(usuario, otp.codigo)
            if settings.DEBUG:
                print(f"[RECUPERACION] OTP para {usuario.username}: {otp.codigo} "
                      f"(email enviado: {enviado})")
            registrar_log(
                'AUTENTICACION',
                'Solicitud de recuperación de contraseña',
                usuario=usuario,
                detalle=f'OTP despachado a {email} (email enviado: {enviado}).',
                request=request,
            )
        else:
            registrar_log(
                'AUTENTICACION',
                'Solicitud de recuperación para correo no registrado',
                detalle=f'Email no asociado a una cuenta activa: {email}.',
                resultado='ERROR',
                request=request,
            )

        return Response({
            'message': 'Si el correo está registrado, recibirás un código de recuperación en breve.'
        }, status=status.HTTP_200_OK)


class RecuperarVerificarView(APIView):
    """
    Paso 2: valida el OTP contra el último código vigente del usuario.
    En caso de éxito devuelve un token temporal de restablecimiento.
    """
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'recuperar_verificar'

    def post(self, request):
        serializer = RecuperarVerificarSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email'].strip()
        codigo = serializer.validated_data['otp'].strip()

        usuario = User.objects.filter(email__iexact=email, is_active=True).first()
        if not usuario:
            registrar_log(
                'AUTENTICACION',
                'Verificación OTP de recuperación fallida',
                detalle=f'Correo no asociado a una cuenta activa: {email}.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'Código inválido o expirado.'},
                            status=status.HTTP_400_BAD_REQUEST)

        # Código maestro SOLO en desarrollo (mismo criterio que el login MFA)
        if settings.DEBUG and codigo == '123456':
            registrar_log(
                'AUTENTICACION',
                'OTP de recuperación verificado (modo desarrollo)',
                usuario=usuario,
                detalle='Validación vía código maestro de desarrollo.',
                request=request,
            )
            uidb64 = urlsafe_base64_encode(force_bytes(usuario.pk))
            token = default_token_generator.make_token(usuario)
            return Response({
                'message': 'Código verificado correctamente (modo desarrollo).',
                'reset_token': f'{uidb64}.{token}',
            }, status=status.HTTP_200_OK)

        otp = OTPCode.objects.filter(user=usuario, usado=False).order_by('-creado_en').first()
        if not otp:
            registrar_log(
                'AUTENTICACION',
                'Verificación OTP de recuperación fallida',
                usuario=usuario,
                detalle='No hay un OTP vigente para el usuario.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'No hay un código vigente. Solicita uno nuevo.'},
                            status=status.HTTP_400_BAD_REQUEST)

        if otp.expira_en <= timezone.now():
            otp.marcar_usado()
            registrar_log(
                'AUTENTICACION',
                'Verificación OTP de recuperación fallida',
                usuario=usuario,
                detalle='El código OTP ha expirado.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'El código ha expirado. Solicita uno nuevo.'},
                            status=status.HTTP_400_BAD_REQUEST)

        if otp.intentos >= OTPCode.MAX_INTENTOS:
            otp.marcar_usado()
            registrar_log(
                'AUTENTICACION',
                'Verificación OTP de recuperación fallida',
                usuario=usuario,
                detalle='Superado el máximo de intentos permitidos.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'Demasiados intentos fallidos. Solicita un nuevo código.'},
                            status=status.HTTP_400_BAD_REQUEST)

        if otp.codigo != codigo:
            otp.intentos += 1
            otp.save(update_fields=['intentos'])
            restantes = OTPCode.MAX_INTENTOS - otp.intentos
            registrar_log(
                'AUTENTICACION',
                'Verificación OTP de recuperación fallida',
                usuario=usuario,
                detalle=f'Código incorrecto. Intentos restantes: {restantes}.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': f'Código incorrecto. Intentos restantes: {restantes}.'},
                            status=status.HTTP_400_BAD_REQUEST)

        otp.marcar_usado()
        registrar_log(
            'AUTENTICACION',
            'OTP de recuperación verificado',
            usuario=usuario,
            detalle='Token temporal de restablecimiento emitido.',
            request=request,
        )
        uidb64 = urlsafe_base64_encode(force_bytes(usuario.pk))
        token = default_token_generator.make_token(usuario)

        return Response({
            'message': 'Código verificado correctamente.',
            'reset_token': f'{uidb64}.{token}',
        }, status=status.HTTP_200_OK)


class RecuperarRestablecerView(APIView):
    """
    Paso 3: recibe el token temporal y la nueva contraseña, y actualiza la cuenta.
    El token de ``default_token_generator`` es de un solo uso (cambia al guardar).
    """
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'recuperar_verificar'

    def post(self, request):
        serializer = RecuperarRestablecerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reset_token = serializer.validated_data['reset_token']
        password = serializer.validated_data['password']

        try:
            uidb64, token = reset_token.split('.', 1)
            uid = force_str(urlsafe_base64_decode(uidb64))
            usuario = User.objects.get(pk=uid, is_active=True)
        except (ValueError, TypeError, UnicodeDecodeError, User.DoesNotExist):
            registrar_log(
                'AUTENTICACION',
                'Restablecimiento de contraseña fallido',
                detalle='Token de restablecimiento inválido o corrupto.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'Token de restablecimiento inválido.'},
                            status=status.HTTP_400_BAD_REQUEST)

        if not default_token_generator.check_token(usuario, token):
            registrar_log(
                'AUTENTICACION',
                'Restablecimiento de contraseña fallido',
                usuario=usuario,
                detalle='El token ha expirado o ya fue utilizado.',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': 'El token ha expirado o ya fue utilizado. Solicita uno nuevo.'},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_password(password, user=usuario)
        except DjangoValidationError as exc:
            registrar_log(
                'AUTENTICACION',
                'Restablecimiento de contraseña fallido',
                usuario=usuario,
                detalle=f'Contraseña rechazada por validadores: {" ".join(exc.messages)}',
                resultado='ERROR',
                request=request,
            )
            return Response({'error': ' '.join(exc.messages)},
                            status=status.HTTP_400_BAD_REQUEST)

        usuario.set_password(password)
        usuario.save(update_fields=['password'])
        # Invalidar cualquier OTP pendiente del usuario
        OTPCode.objects.filter(user=usuario, usado=False).update(usado=True)

        registrar_log(
            'AUTENTICACION',
            'Contraseña restablecida',
            usuario=usuario,
            detalle='Restablecimiento completado vía OTP de recuperación.',
            request=request,
        )

        return Response({
            'message': 'Contraseña actualizada correctamente. Ya puedes iniciar sesión.'
        }, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# ALTA DE USUARIOS INTERNOS (con contraseña autogenerada y correo de bienvenida)
# ---------------------------------------------------------------------------
class RegistrarUsuarioView(APIView):
    """
    Crea un usuario del personal. Si no se envía contraseña, se genera una
    segura y se envía por correo junto con el mensaje de bienvenida.
    Solo accesible para ADMINISTRADOR.
    """
    permission_classes = [IsAuthenticated, EsAdministrador]

    @transaction.atomic
    def post(self, request):
        serializer = RegistroUsuarioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        username = data['username'].strip()
        email = data['email'].strip().lower()
        rol = data.get('rol', 'ASISTENTE')

        if User.objects.filter(username__iexact=username).exists():
            return Response({'error': 'Ya existe un usuario con ese nombre de usuario.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if User.objects.filter(email__iexact=email).exists():
            return Response({'error': 'Ya existe un usuario con ese correo electrónico.'},
                            status=status.HTTP_400_BAD_REQUEST)

        password_plana = (data.get('password') or '').strip()
        password_generada = False
        if not password_plana:
            # Alfabeto sin caracteres ambiguos (0/O, 1/l/I)
            password_plana = get_random_string(
                12,
                'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'
            )
            password_generada = True

        usuario = User.objects.create_user(
            username=username,
            email=email,
            password=password_plana,
            first_name=data.get('first_name') or '',
            last_name=data.get('last_name') or '',
            is_active=True,
        )

        # Compatibilidad con señal automática o creación manual del perfil
        perfil, _ = PerfilUsuario.objects.get_or_create(
            user=usuario, defaults={'rol': rol}
        )
        if perfil.rol != rol:
            perfil.rol = rol
            perfil.save(update_fields=['rol'])

        enviado = enviar_bienvenida(usuario, password_plana, rol=rol)

        mensaje = 'Usuario creado correctamente.'
        if not enviado:
            mensaje += ' No se pudo enviar el correo de bienvenida (revisa la configuración SMTP).'

        return Response({
            'message': mensaje,
            'username': usuario.username,
            'email': usuario.email,
            'rol': rol,
            'password_generada': password_generada,
            'email_enviado': enviado,
        }, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# MI CUENTA: PERFIL Y CAMBIO DE CONTRASEÑA DEL USUARIO AUTENTICADO
# ---------------------------------------------------------------------------
class PerfilUsuarioView(APIView):
    """
    Datos del usuario autenticado (Mi Cuenta).

      - GET:   devuelve username, nombres, email, rol y teléfono.
      - PATCH: actualiza nombres, email y teléfono del propio usuario.

    El teléfono vive en ``PerfilUsuario``; se protege con ``hasattr`` para no
    romper si el modelo cambia.
    """
    permission_classes = [IsAuthenticated]

    @staticmethod
    def _serializar(user):
        perfil = getattr(user, 'perfil', None)
        return {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'rol': perfil.rol if perfil else 'ASISTENTE',
            'telefono': (getattr(perfil, 'telefono', '') or '') if perfil else '',
        }

    def get(self, request):
        return Response(self._serializar(request.user), status=status.HTTP_200_OK)

    def patch(self, request):
        user = request.user
        data = request.data or {}

        if 'first_name' in data:
            user.first_name = (data.get('first_name') or '').strip()
        if 'last_name' in data:
            user.last_name = (data.get('last_name') or '').strip()
        if 'email' in data:
            email_nuevo = (data.get('email') or '').strip().lower()
            if email_nuevo and User.objects.filter(
                email__iexact=email_nuevo
            ).exclude(pk=user.pk).exists():
                return Response(
                    {'error': 'Ese correo ya está en uso por otro usuario.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.email = email_nuevo
        user.save()

        perfil = getattr(user, 'perfil', None)
        if perfil is not None and hasattr(perfil, 'telefono') and 'telefono' in data:
            perfil.telefono = (data.get('telefono') or '').strip()
            perfil.save(update_fields=['telefono'])

        registrar_log(
            'AUTENTICACION',
            'Perfil de usuario actualizado',
            usuario=user,
            detalle='Actualización de datos personales desde "Mi Cuenta".',
            request=request,
        )
        return Response(self._serializar(user), status=status.HTTP_200_OK)


class CambiarPasswordView(APIView):
    """Cambio de contraseña del usuario autenticado (valida la actual)."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        actual = (request.data.get('password_actual') or '').strip()
        nueva = (request.data.get('password_nueva') or '').strip()

        if not actual or not nueva:
            return Response(
                {'error': 'Debes indicar la contraseña actual y la nueva.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not user.check_password(actual):
            registrar_log(
                'AUTENTICACION',
                'Cambio de contraseña fallido',
                usuario=user,
                detalle='La contraseña actual no coincide.',
                resultado='ERROR',
                request=request,
            )
            return Response(
                {'error': 'La contraseña actual es incorrecta.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if actual == nueva:
            return Response(
                {'error': 'La nueva contraseña debe ser distinta a la actual.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_password(nueva, user=user)
        except DjangoValidationError as exc:
            return Response(
                {'error': ' '.join(exc.messages)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.set_password(nueva)
        user.save(update_fields=['password'])
        # Invalidar cualquier OTP pendiente del usuario
        OTPCode.objects.filter(user=user, usado=False).update(usado=True)

        registrar_log(
            'AUTENTICACION',
            'Contraseña cambiada',
            usuario=user,
            detalle='El usuario cambió su contraseña desde "Mi Cuenta".',
            request=request,
        )
        return Response(
            {'message': 'Contraseña actualizada correctamente.'},
            status=status.HTTP_200_OK,
        )
