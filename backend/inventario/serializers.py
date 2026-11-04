from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.db.models import Sum
from django.db.models.functions import Coalesce

from .models import (
    Producto, Lote, Categoria, MovimientoInventario, Proveedor,
    OrdenCompra, PerfilUsuario, KitProcedimiento, KitDetalle, OTPCode,
    RegistroAuditoria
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
    class Meta:
        model = Lote
        fields = '__all__'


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
            'dias_restantes',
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

class OrdenCompraSerializer(serializers.ModelSerializer):
    proveedor_nombre = serializers.ReadOnlyField(source='proveedor.nombre_fantasia')
    creado_por_nombre = serializers.ReadOnlyField(source='creado_por.user.username')
    lotes = LoteSerializer(many=True, read_only=True)
    class Meta:
        model = OrdenCompra
        fields = '__all__'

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
