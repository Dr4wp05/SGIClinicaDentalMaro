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
from django.db.models import Sum, F, ExpressionWrapper, DecimalField, Q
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

from .models import Producto, Lote, Categoria, MovimientoInventario, Proveedor, PerfilUsuario, OrdenCompra, RegistroAuditoria
from .services.dolar import obtener_dolar_clp
from .audit import registrar_log, AuditoriaAccesoMixin
from .serializers import (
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
    queryset = Lote.objects.all()
    serializer_class = LoteSerializer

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
    queryset = OrdenCompra.objects.all().order_by('-fecha_creacion')
    serializer_class = OrdenCompraSerializer

    @action(detail=False, methods=['post'], url_path='generar-sugerencias')
    def generar_sugerencias(self, request):
        productos = Producto.objects.filter(activo=True)
        criticos_por_proveedor = {}

        proveedor_def, _ = Proveedor.objects.get_or_create(
            rut_empresa="77.777.777-7",
            defaults={
                'nombre_fantasia': 'Proveedor Central Clínico',
                'contacto_nombre': 'Ejecutivo de Ventas',
                'email': 'ventas@proveedor.cl',
                'telefono': '+56912345678'
            }
        )

        for p in productos:
            stock_total = p.lotes.aggregate(total=Coalesce(Sum('cantidad_actual'), 0))['total']
            
            if stock_total <= p.stock_minimo:
                prov = p.proveedor_habitual or proveedor_def
                if prov.id not in criticos_por_proveedor:
                    criticos_por_proveedor[prov.id] = []
                
                criticos_por_proveedor[prov.id].append({
                    'producto': p,
                    'cantidad_sugerida': max(p.stock_minimo * 2, 10)
                })

        if not criticos_por_proveedor:
            return Response({
                'error': 'No hay productos en stock crítico para generar sugerencias.'
            }, status=status.HTTP_400_BAD_REQUEST)

        perfil_usuario = getattr(request.user, 'perfil', None) or PerfilUsuario.objects.first()
        if not perfil_usuario:
            user_def, _ = User.objects.get_or_create(username='sistema_maro')
            perfil_usuario, _ = PerfilUsuario.objects.get_or_create(user=user_def, defaults={'rol': 'ADMINISTRADOR'})

        ordenes_creadas = []
        with transaction.atomic():
            for prov_id, items in criticos_por_proveedor.items():
                orden = OrdenCompra.objects.create(
                    proveedor_id=prov_id,
                    creado_por=perfil_usuario,
                    estado='borrador'
                )
                for item in items:
                    prod = item['producto']
                    cant = item['cantidad_sugerida']
                    Lote.objects.create(
                        producto=prod,
                        orden_compra=orden,
                        numero_lote=f"PENDIENTE-OC-{orden.id}",
                        fecha_compra=timezone.now().date(),
                        fecha_vencimiento=timezone.now().date() + timezone.timedelta(days=365),
                        costo_unitario=0.0,
                        cantidad_inicial=cant,
                        cantidad_actual=0,
                        agotado=True
                    )
                ordenes_creadas.append(orden.id)

        ordenes = OrdenCompra.objects.filter(id__in=ordenes_creadas)
        serializer = self.get_serializer(ordenes, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def cambiar_estado(self, request, pk=None):
        orden = self.get_object()
        nuevo_estado = request.data.get('estado')
        if nuevo_estado not in ['borrador', 'enviada', 'recibida', 'cancelada']:
            return Response({'error': 'Estado inválido.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            orden.estado = nuevo_estado
            
            if nuevo_estado == 'enviada':
                destino_correo = "alonsorodriguezcaceres@gmail.com"
                
                items_detalle = ""
                for lote in orden.lotes.all():
                    items_detalle += f" - {lote.producto.nombre}: {lote.cantidad_inicial} unidades\n"

                asunto = f"[SIMULACIÓN] Nueva Orden de Compra #{orden.id} - Clínica Dental"
                mensaje = f"""
Estimado Proveedor ({orden.proveedor.nombre_fantasia}),
Se ha generado una nueva Orden de Compra por quiebre/stock crítico en nuestro inventario.
Detalles de la Orden #{orden.id}:

Fecha de emisión: {orden.fecha_creacion.strftime('%d/%m/%Y %H:%M')}
Proveedor de destino: {orden.proveedor.nombre_fantasia}
Creado por: {orden.creado_por.user.get_full_name() or orden.creado_por.user.username}
Insumos solicitados:

{items_detalle}
Por favor confirmar la recepción y procesar el despacho a la brevedad.
Atentamente,
Sistema de Gestión e Inventario Clínico MARO
"""
                send_mail(
                    asunto,
                    mensaje,
                    settings.DEFAULT_FROM_EMAIL if hasattr(settings, 'DEFAULT_FROM_EMAIL') else 'no-reply@maroclinica.cl',
                    [destino_correo],
                    fail_silently=False,
                )
            elif nuevo_estado == 'recibida':
                orden.fecha_recepcion = timezone.now()
                for lote in orden.lotes.all():
                    if lote.cantidad_actual == 0:
                        lote.cantidad_actual = lote.cantidad_inicial
                        lote.agotado = False
                        lote.numero_lote = f"LOTE-OC{orden.id}-{lote.id}"
                        lote.save()

                        perfil_usuario = getattr(request.user, 'perfil', None) or PerfilUsuario.objects.first()
                        MovimientoInventario.objects.create(
                            lote=lote,
                            usuario=perfil_usuario,
                            tipo_movimiento='ENTRADA',
                            cantidad=lote.cantidad_inicial,
                            motivo_perdida=f"Recepción de Orden de Compra #{orden.id}"
                        )
            orden.save()

        serializer = self.get_serializer(orden)
        return Response(serializer.data)

class AlertaViewSet(viewsets.ViewSet):
    def _obtener_ids_stock_critico(self):
        productos = Producto.objects.filter(activo=True)
        criticos_ids = []
        for p in productos:
            total_stock = p.lotes.aggregate(total=Coalesce(Sum('cantidad_actual'), 0))['total']
            if total_stock <= p.stock_minimo:
                criticos_ids.append(p.id)
        return criticos_ids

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
        lotes = Lote.objects.all().select_related('producto', 'producto__categoria')
        data = []

        for l in lotes:
            data.append({
                'ID Lote': l.id,
                'Producto': l.producto.nombre,
                'Categoría': l.producto.categoria.nombre if l.producto.categoria else 'N/A',
                'N° Lote': l.numero_lote,
                'Cantidad Inicial': l.cantidad_inicial,
                'Cantidad Actual': l.cantidad_actual,
                'Costo Unitario ($)': l.costo_unitario,
                'Fecha Vencimiento': l.fecha_vencimiento.strftime('%d/%m/%Y') if l.fecha_vencimiento else '',
                'Agotado': 'Sí' if l.agotado else 'No'
            })

        df = pd.DataFrame(data)
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = 'attachment; filename="inventario_clinica_maro.xlsx"'
        
        with pd.ExcelWriter(response, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Stock Actual')

        return response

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
    permission_classes = [IsAuthenticated]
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
        data = [{
            'Fecha y Hora': r.fecha_hora.strftime('%d/%m/%Y %H:%M:%S'),
            'Categoría': r.get_categoria_display(),
            'Acción': r.accion,
            'Usuario': (r.usuario.get_full_name() or r.usuario.username) if r.usuario else 'Sistema',
            'Rol': getattr(getattr(r.usuario, 'perfil', None), 'rol', 'N/A') if r.usuario else 'N/A',
            'Detalle': r.detalle or '',
            'Resultado': r.get_resultado_display(),
            'IP': r.ip or '',
        } for r in qs]

        df = pd.DataFrame(data)
        response = HttpResponse(
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        response['Content-Disposition'] = 'attachment; filename="auditoria_clinica_maro.xlsx"'
        with pd.ExcelWriter(response, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='Auditoría')
        return response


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
                    lotes_disponibles = Lote.objects.select_for_update().filter(
                        producto=detalle.producto,
                        cantidad_actual__gt=0,
                        agotado=False
                    ).order_by('fecha_vencimiento')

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
class EsAdministrador(BasePermission):
    """Permite el acceso únicamente a usuarios con rol ADMINISTRADOR o superuser."""
    message = 'Solo un administrador puede realizar esta acción.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.user.is_superuser:
            return True
        perfil = getattr(request.user, 'perfil', None)
        return bool(perfil and perfil.rol == 'ADMINISTRADOR')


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
