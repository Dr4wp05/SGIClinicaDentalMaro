from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.db.models import Sum
from django.db.models.functions import Coalesce

from .models import (
    Producto, Lote, Categoria, MovimientoInventario, Proveedor,
    OrdenCompra, PerfilUsuario, KitProcedimiento, KitDetalle, OTPCode,
    RegistroAuditoria, DetalleOrdenCompra, ConteoFisico, EventoLote
)

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        
        # Inyectar claims personalizados en el Token JWT
        perfil = getattr(user, 'perfil', None)
        token['username'] = user.username
        token['email'] = user.email
        token['first_name'] = user.first_name
        token['last_name'] = user.last_name
        token['rol'] = perfil.rol if perfil else 'ASISTENTE'
        
        return token

    def validate(self, attrs):
        # Solo validamos credenciales; NO emitimos tokens todavía.
        # Los tokens se emiten tras verificar el OTP en /api/token/verify-otp/.
        super().validate(attrs)
        return {
            'otp_required': True,
            'username': self.user.username,
        }


class VerifyOTPSerializer(serializers.Serializer):
    username = serializers.CharField()
    otp = serializers.CharField(min_length=6, max_length=6)

class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = '__all__'

class ProveedorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Proveedor
        fields = '__all__'

class LoteSerializer(serializers.ModelSerializer):
    producto_nombre = serializers.ReadOnlyField(source='producto.nombre')
    bloqueado_por_nombre = serializers.SerializerMethodField()

    class Meta:
        model = Lote
        fields = '__all__'
        # El bloqueo solo se cambia con las acciones bloquear/desbloquear (quedan en el historial)
        read_only_fields = ['bloqueado', 'motivo_bloqueo', 'fecha_bloqueo', 'bloqueado_por']

    def get_bloqueado_por_nombre(self, obj):
        u = obj.bloqueado_por.user if obj.bloqueado_por_id else None
        return (u.get_full_name() or u.username) if u else None


class AlertaVencimientoSerializer(serializers.ModelSerializer):
    """Serializer enriquecido para el panel de alertas del Dashboard."""
    producto_id = serializers.ReadOnlyField(source='producto.id')
    producto_nombre = serializers.ReadOnlyField(source='producto.nombre')
    categoria_nombre = serializers.ReadOnlyField(source='producto.categoria.nombre')
    proveedor_nombre = serializers.ReadOnlyField(source='producto.proveedor_habitual.nombre_fantasia')
    unidad_medida = serializers.ReadOnlyField(source='producto.unidad_medida')
    dias_restantes = serializers.SerializerMethodField()

    class Meta:
        model = Lote
        fields = [
            'id', 'numero_lote', 'fecha_vencimiento', 'cantidad_actual',
            'costo_unitario', 'producto_id', 'producto_nombre',
            'categoria_nombre', 'proveedor_nombre', 'unidad_medida',
            'dias_restantes', 'bloqueado',
        ]

    def get_dias_restantes(self, obj):
        from django.utils import timezone
        if not obj.fecha_vencimiento:
            return None
        return (obj.fecha_vencimiento - timezone.now().date()).days


class AlertaStockCriticoSerializer(serializers.ModelSerializer):
    """Serializer enriquecido para productos bajo stock mínimo."""
    categoria_nombre = serializers.ReadOnlyField(source='categoria.nombre')
    proveedor_nombre = serializers.ReadOnlyField(source='proveedor_habitual.nombre_fantasia')
    stock_total = serializers.SerializerMethodField()
    faltante = serializers.SerializerMethodField()

    class Meta:
        model = Producto
        fields = [
            'id', 'nombre', 'stock_minimo', 'unidad_medida',
            'categoria_nombre', 'proveedor_nombre', 'stock_total', 'faltante',
        ]

    def get_stock_total(self, obj):
        return obj.lotes.aggregate(total=Coalesce(Sum('cantidad_actual'), 0))['total']

    def get_faltante(self, obj):
        total = obj.lotes.aggregate(total=Coalesce(Sum('cantidad_actual'), 0))['total']
        return max(obj.stock_minimo - total, 0)

class ProductoSerializer(serializers.ModelSerializer):
    categoria_nombre = serializers.ReadOnlyField(source='categoria.nombre')
    proveedor_nombre = serializers.ReadOnlyField(source='proveedor_habitual.nombre_fantasia')
    stock_total = serializers.SerializerMethodField()
    lotes = LoteSerializer(many=True, read_only=True)
    
    class Meta:
        model = Producto
        fields = '__all__'

    def get_stock_total(self, obj):
        return obj.lotes.aggregate(total=Coalesce(Sum('cantidad_actual'), 0))['total']

class MovimientoInventarioSerializer(serializers.ModelSerializer):
    lote_detalle = LoteSerializer(source='lote', read_only=True)
    # Agregamos estos dos campos para que el frontend pueda mostrarlos
    usuario_nombre = serializers.ReadOnlyField(source='usuario.user.first_name')
    usuario_apellido = serializers.ReadOnlyField(source='usuario.user.last_name')
    usuario_rol = serializers.ReadOnlyField(source='usuario.rol')

    class Meta:
        model = MovimientoInventario
        fields = '__all__'

class DetalleOrdenCompraSerializer(serializers.ModelSerializer):
    producto_nombre = serializers.ReadOnlyField(source='producto.nombre')
    unidad_medida = serializers.ReadOnlyField(source='producto.unidad_medida')
    producto_activo = serializers.ReadOnlyField(source='producto.activo')
    pendiente = serializers.ReadOnlyField()

    class Meta:
        model = DetalleOrdenCompra
        fields = [
            'id', 'producto', 'producto_nombre', 'unidad_medida', 'producto_activo',
            'cantidad', 'cantidad_recibida', 'pendiente', 'costo_unitario', 'lote_recibido',
        ]


class OrdenCompraSerializer(serializers.ModelSerializer):
    proveedor_nombre = serializers.ReadOnlyField(source='proveedor.nombre_fantasia')
    creado_por_nombre = serializers.ReadOnlyField(source='creado_por.user.username')
    lotes = LoteSerializer(many=True, read_only=True)
    detalles = DetalleOrdenCompraSerializer(many=True, read_only=True)
    lineas_validas = serializers.SerializerMethodField()
    total_estimado = serializers.SerializerMethodField()
    unidades_pendientes = serializers.SerializerMethodField()
    requiere_completar = serializers.SerializerMethodField()
    requiere_revision = serializers.SerializerMethodField()

    class Meta:
        model = OrdenCompra
        fields = [
            'id', 'proveedor', 'proveedor_nombre', 'creado_por', 'creado_por_nombre', 'estado',
            'fecha_creacion', 'fecha_recepcion', 'lotes', 'detalles', 'lineas_validas',
            'total_estimado', 'unidades_pendientes', 'requiere_completar', 'requiere_revision',
        ]
        read_only_fields = ['creado_por', 'estado', 'fecha_creacion', 'fecha_recepcion']

    def _validas(self, obj):
        return [d for d in obj.detalles.all() if d.cantidad > 0 and d.producto.activo]

    def get_lineas_validas(self, obj):
        return len(self._validas(obj))

    def get_total_estimado(self, obj):
        return float(sum(d.cantidad * (d.costo_unitario or 0) for d in obj.detalles.all()))

    def get_unidades_pendientes(self, obj):
        if obj.estado == 'cancelada':
            return 0
        return sum(d.pendiente for d in obj.detalles.all())

    def get_requiere_completar(self, obj):
        # Borrador sin líneas válidas: hay que completarlo antes de enviarlo
        return obj.estado == 'borrador' and not self._validas(obj)

    def get_requiere_revision(self, obj):
        # Orden histórica ya enviada/recibida sin detalle registrado: revisar a mano
        return obj.estado != 'borrador' and not obj.detalles.exists()

class KitDetalleSerializer(serializers.ModelSerializer):
    producto_nombre = serializers.ReadOnlyField(source='producto.nombre')
    
    class Meta:
        model = KitDetalle
        fields = ['id', 'producto', 'producto_nombre', 'cantidad_necesaria']

class KitProcedimientoSerializer(serializers.ModelSerializer):
    insumos = KitDetalleSerializer(many=True, read_only=True)
    
    class Meta:
        model = KitProcedimiento
        fields = ['id', 'nombre', 'descripcion', 'activo', 'insumos']


class RegistroAuditoriaSerializer(serializers.ModelSerializer):
    usuario_nombre = serializers.SerializerMethodField()
    usuario_rol = serializers.SerializerMethodField()

    class Meta:
        model = RegistroAuditoria
        fields = [
            'id', 'fecha_hora', 'categoria', 'accion',
            'usuario', 'usuario_nombre', 'usuario_rol',
            'detalle', 'resultado', 'ip',
        ]

    def get_usuario_nombre(self, obj):
        if not obj.usuario:
            return 'Sistema'
        return obj.usuario.get_full_name() or obj.usuario.username

    def get_usuario_rol(self, obj):
        perfil = getattr(obj.usuario, 'perfil', None) if obj.usuario else None
        return perfil.rol if perfil else 'N/A'



class EventoLoteSerializer(serializers.ModelSerializer):
    usuario_nombre = serializers.SerializerMethodField()

    class Meta:
        model = EventoLote
        fields = ['id', 'tipo', 'motivo', 'usuario_nombre', 'fecha']

    def get_usuario_nombre(self, obj):
        u = obj.usuario.user
        return u.get_full_name() or u.username


class ConteoFisicoSerializer(serializers.ModelSerializer):
    numero_lote = serializers.ReadOnlyField(source='lote.numero_lote')
    producto_nombre = serializers.ReadOnlyField(source='lote.producto.nombre')
    stock_actual = serializers.ReadOnlyField(source='lote.cantidad_actual')
    diferencia = serializers.ReadOnlyField()
    contado_por_nombre = serializers.SerializerMethodField()
    revisado_por_nombre = serializers.SerializerMethodField()

    class Meta:
        model = ConteoFisico
        fields = [
            'id', 'lote', 'numero_lote', 'producto_nombre', 'cantidad_sistema', 'cantidad_contada',
            'diferencia', 'stock_actual', 'motivo', 'contado_por_nombre', 'fecha_conteo', 'estado',
            'revisado_por_nombre', 'fecha_revision', 'comentario_revision', 'cantidad_ajustada',
        ]

    @staticmethod
    def _nombre(perfil):
        if not perfil:
            return None
        return perfil.user.get_full_name() or perfil.user.username

    def get_contado_por_nombre(self, obj):
        return self._nombre(obj.contado_por)

    def get_revisado_por_nombre(self, obj):
        return self._nombre(obj.revisado_por)
