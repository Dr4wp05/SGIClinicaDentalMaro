import random
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta

class PerfilUsuario(models.Model):
    ROLES = [
        ('ADMINISTRADOR', 'Administrador'),
        ('BODEGA', 'Encargado de Bodega'),
        ('DENTISTA', 'Dentista'),
        ('ASISTENTE', 'Asistente'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    rol = models.CharField(max_length=20, choices=ROLES, default='ASISTENTE')
    rut = models.CharField(max_length=12, blank=True, null=True)
    telefono = models.CharField(max_length=20, blank=True, null=True)

    def __str__(self):
        return f"{self.user.username} ({self.get_rol_display()})"

class Categoria(models.Model):

    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.nombre

class Proveedor(models.Model):
    rut_empresa = models.CharField(max_length=12, unique=True)
    nombre_fantasia = models.CharField(max_length=150)
    contacto_nombre = models.CharField(max_length=100, blank=True, null=True)
    telefono = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)

    def __str__(self):
        return self.nombre_fantasia

class Producto(models.Model):
    UNIDADES = [
        ('caja', 'Caja'),
        ('cartucho', 'Cartucho'),
        ('frasco', 'Frasco'),
        ('tubo', 'Tubo'),
        ('kit', 'Kit'),
        ('unidad', 'Unidad'),
    ]
    codigo_barras = models.CharField(max_length=100, unique=True)
    nombre = models.CharField(max_length=200)
    marca = models.CharField(max_length=100, blank=True, null=True)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name='productos')
    proveedor_habitual = models.ForeignKey(Proveedor, on_delete=models.SET_NULL, null=True, blank=True, related_name='productos_habituales')
    unidad_medida = models.CharField(max_length=20, choices=UNIDADES, default='unidad')
    stock_minimo = models.PositiveIntegerField(default=5)
    activo = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nombre} ({self.marca})"

class OrdenCompra(models.Model):
    ESTADOS = [
        ('borrador', 'Borrador'),
        ('enviada', 'Enviada'),
        ('parcial', 'Recibida parcialmente'),
        ('recibida', 'Recibida'),
        ('cancelada', 'Cancelada'),
    ]
    proveedor = models.ForeignKey(Proveedor, on_delete=models.PROTECT, related_name='ordenes_compra')
    creado_por = models.ForeignKey(PerfilUsuario, on_delete=models.PROTECT, related_name='ordenes_creadas')
    estado = models.CharField(max_length=20, choices=ESTADOS, default='borrador')
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_recepcion = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"OC #{self.id} - {self.proveedor.nombre_fantasia}"

    def lineas_validas(self):
        """Líneas con cantidad > 0 de insumos activos (requisito para enviar la orden)."""
        return self.detalles.filter(cantidad__gt=0, producto__activo=True)

class Lote(models.Model):
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='lotes')
    orden_compra = models.ForeignKey(OrdenCompra, on_delete=models.SET_NULL, null=True, blank=True, related_name='lotes')
    numero_lote = models.CharField(max_length=100)
    fecha_compra = models.DateField()
    fecha_vencimiento = models.DateField()
    costo_unitario = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    cantidad_inicial = models.PositiveIntegerField()
    cantidad_actual = models.PositiveIntegerField()
    agotado = models.BooleanField(default=False)
    fecha_agotado = models.DateTimeField(null=True, blank=True)
    # Bloqueo (cuarentena): un lote bloqueado no se puede consumir ni entra en FEFO
    bloqueado = models.BooleanField(default=False, db_index=True)
    motivo_bloqueo = models.TextField(blank=True, null=True)
    fecha_bloqueo = models.DateTimeField(null=True, blank=True)
    bloqueado_por = models.ForeignKey(
        'PerfilUsuario', on_delete=models.SET_NULL, null=True, blank=True, related_name='lotes_bloqueados'
    )

    def __str__(self):
        return f"Lote {self.numero_lote} - {self.producto.nombre}"

class Ubicacion(models.Model):
    nombre = models.CharField(max_length=100) # ej: Bodega, Box 1, Box 2 Maró Kids

    def __str__(self):
        return self.nombre

class MovimientoInventario(models.Model):
    TIPOS = [
        ('ENTRADA', 'Entrada por compra'),
        ('TRASLADO', 'Traslado entre ubicaciones'),
        ('CONSUMO', 'Consumo en procedimiento'),
        ('MERMA_PERDIDA', 'Pérdida / Dañado / Extravío'),
        ('MERMA_VENCIMIENTO', 'Vencimiento'),
        ('AJUSTE', 'Ajuste de inventario'),
    ]
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name='movimientos')
    usuario = models.ForeignKey(PerfilUsuario, on_delete=models.PROTECT, related_name='movimientos_registrados')
    origen = models.ForeignKey(Ubicacion, on_delete=models.SET_NULL, null=True, blank=True, related_name='movimientos_origen')
    destino = models.ForeignKey(Ubicacion, on_delete=models.SET_NULL, null=True, blank=True, related_name='movimientos_destino')
    tipo_movimiento = models.CharField(max_length=20, choices=TIPOS)
    cantidad = models.IntegerField()
    fecha_hora = models.DateTimeField(auto_now_add=True)
    motivo_perdida = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.tipo_movimiento} ({self.cantidad}) - {self.lote.producto.nombre}"

class KitProcedimiento(models.Model):
    nombre = models.CharField(max_length=150, unique=True) # ej: "Kit Endodoncia"
    descripcion = models.TextField(blank=True, null=True)
    activo = models.BooleanField(default=True)

    def __str__(self):
        return self.nombre

class KitDetalle(models.Model):
    kit = models.ForeignKey(KitProcedimiento, on_delete=models.CASCADE, related_name='insumos')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    cantidad_necesaria = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.cantidad_necesaria}x {self.producto.nombre} en {self.kit.nombre}"


class RegistroAuditoria(models.Model):
    """
    Bitácora unificada de eventos del sistema (login, inventario, admin, etc.).
    """
    CATEGORIAS = [
        ('INVENTARIO', 'Inventario'),
        ('AUTENTICACION', 'Autenticación'),
        ('MONITOREO', 'Monitoreo'),
        ('ADMINISTRACION', 'Administración'),
        ('SISTEMA', 'Sistema'),
    ]
    RESULTADOS = [
        ('EXITO', 'Éxito'),
        ('ERROR', 'Error'),
    ]

    fecha_hora = models.DateTimeField(auto_now_add=True, db_index=True)
    categoria = models.CharField(max_length=20, choices=CATEGORIAS, default='SISTEMA', db_index=True)
    accion = models.CharField(max_length=150)
    usuario = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='registros_auditoria'
    )
    detalle = models.TextField(blank=True, null=True)
    resultado = models.CharField(max_length=10, choices=RESULTADOS, default='EXITO', db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ['-fecha_hora']
        verbose_name = 'Registro de auditoría'
        verbose_name_plural = 'Registros de auditoría'

    def __str__(self):
        return f"[{self.categoria}] {self.accion} - {self.resultado}"

    # ----- INMUTABILIDAD A NIVEL DE MODELO -----
    def save(self, *args, **kwargs):
        """Bloquea modificaciones: la bitácora es append-only."""
        if not self._state.adding:
            raise ValueError(
                'Los registros de auditoría son inmutables: no pueden modificarse.'
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Bloquea eliminaciones: la bitácora es append-only."""
        raise ValueError(
            'Los registros de auditoría son inmutables: no pueden eliminarse.'
        )


class OTPCode(models.Model):
    """
    Código OTP de un solo uso para autenticación multifactor (MFA).
    Expira a los 5 minutos y se invalida tras 3 intentos fallidos.
    """
    MAX_INTENTOS = 3
    MINUTOS_EXPIRACION = 5

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='otp_codes')
    codigo = models.CharField(max_length=6)
    creado_en = models.DateTimeField(auto_now_add=True)
    expira_en = models.DateTimeField()
    usado = models.BooleanField(default=False)
    intentos = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['-creado_en']

    def __str__(self):
        return f"OTP {self.user.username} - {'usado' if self.usado else 'activo'}"

    @classmethod
    def generar_para(cls, user):
        """Invalida OTPs previos y crea uno nuevo."""
        cls.objects.filter(user=user, usado=False).update(usado=True)
        codigo = f"{random.randint(0, 999999):06d}"
        return cls.objects.create(
            user=user,
            codigo=codigo,
            expira_en=timezone.now() + timedelta(minutes=cls.MINUTOS_EXPIRACION),
        )

    def esta_vigente(self):
        return (not self.usado) and self.expira_en > timezone.now() and self.intentos < self.MAX_INTENTOS

    def marcar_usado(self):
        self.usado = True
        self.save(update_fields=['usado'])



class DetalleOrdenCompra(models.Model):
    """
    Línea de una orden de compra. En bases antiguas esta tabla ya existía con las
    líneas históricas; la migración 0005 la adopta (no la recrea).
    """
    orden = models.ForeignKey(OrdenCompra, on_delete=models.CASCADE, related_name='detalles')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name='lineas_compra')
    cantidad = models.PositiveIntegerField()
    cantidad_recibida = models.PositiveIntegerField(default=0)
    costo_unitario = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    # Último lote generado al recibir esta línea (se conserva el campo histórico)
    lote_recibido = models.ForeignKey(Lote, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['id']

    @property
    def pendiente(self):
        return max(self.cantidad - self.cantidad_recibida, 0)

    def __str__(self):
        return f"OC #{self.orden_id}: {self.cantidad}x {self.producto.nombre}"


class RecepcionCompra(models.Model):
    """
    Un evento de recepción (total o parcial) de una orden. ``clave`` es única:
    un doble clic o un reintento con la misma clave no vuelve a ingresar stock.
    """
    orden = models.ForeignKey(OrdenCompra, on_delete=models.PROTECT, related_name='recepciones')
    clave = models.CharField(max_length=64, unique=True)
    usuario = models.ForeignKey(PerfilUsuario, on_delete=models.PROTECT, related_name='recepciones')
    fecha = models.DateTimeField(auto_now_add=True)
    observacion = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-fecha']


class RecepcionLinea(models.Model):
    recepcion = models.ForeignKey(RecepcionCompra, on_delete=models.CASCADE, related_name='lineas')
    detalle = models.ForeignKey(DetalleOrdenCompra, on_delete=models.PROTECT, related_name='recepciones')
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name='recepciones')
    cantidad = models.PositiveIntegerField()


class EventoLote(models.Model):
    """Historial de acciones sobre un lote (bloqueo, desbloqueo, retiro)."""
    TIPOS = [
        ('BLOQUEO', 'Bloqueo'),
        ('DESBLOQUEO', 'Desbloqueo'),
        ('RETIRO', 'Retiro de lote'),
    ]
    lote = models.ForeignKey(Lote, on_delete=models.CASCADE, related_name='eventos')
    tipo = models.CharField(max_length=20, choices=TIPOS)
    motivo = models.TextField()
    usuario = models.ForeignKey(PerfilUsuario, on_delete=models.PROTECT, related_name='eventos_lote')
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha']


class ConteoFisico(models.Model):
    """
    Conteo físico de un lote. No modifica el stock hasta que un administrador
    lo aprueba; al aprobarse se registra un movimiento de AJUSTE.
    """
    ESTADOS = [
        ('PENDIENTE', 'Pendiente de aprobación'),
        ('APROBADO', 'Aprobado'),
        ('RECHAZADO', 'Rechazado'),
    ]
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name='conteos')
    cantidad_sistema = models.IntegerField(help_text='Stock del sistema al momento del conteo')
    cantidad_contada = models.PositiveIntegerField()
    motivo = models.TextField()
    contado_por = models.ForeignKey(PerfilUsuario, on_delete=models.PROTECT, related_name='conteos_realizados')
    fecha_conteo = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=10, choices=ESTADOS, default='PENDIENTE', db_index=True)
    revisado_por = models.ForeignKey(
        PerfilUsuario, on_delete=models.PROTECT, null=True, blank=True, related_name='conteos_revisados'
    )
    fecha_revision = models.DateTimeField(null=True, blank=True)
    comentario_revision = models.TextField(blank=True, default='')
    cantidad_ajustada = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ['-fecha_conteo']

    @property
    def diferencia(self):
        return self.cantidad_contada - self.cantidad_sistema
