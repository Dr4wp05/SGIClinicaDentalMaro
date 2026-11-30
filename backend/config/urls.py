from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter, SimpleRouter
from rest_framework_simplejwt.views import TokenRefreshView

from inventario.views import (
    CustomTokenObtainPairView,
    VerifyOTPView,
    usuario_actual_view,
    ProductoViewSet,
    LoteViewSet,
    CategoriaViewSet,
    ProveedorViewSet,
    MovimientoViewSet,
    OrdenCompraViewSet,
    AlertaViewSet,
    ReportesViewSet,
    BIViewSet,
    CargaMasivaViewSet,
    KitProcedimientoViewSet,
    KitDetalleViewSet,
    AuditoriaViewSet,
    ConteoFisicoViewSet,
    RecuperarSolicitarView,
    RecuperarVerificarView,
    RecuperarRestablecerView,
    RegistrarUsuarioView,
    LogoutView,
    PerfilUsuarioView,
    CambiarPasswordView,
)

router = DefaultRouter()
router.register(r'productos', ProductoViewSet, basename='productos')
router.register(r'lotes', LoteViewSet, basename='lotes')
router.register(r'categorias', CategoriaViewSet, basename='categorias')
router.register(r'proveedores', ProveedorViewSet, basename='proveedores')
router.register(r'movimientos', MovimientoViewSet, basename='movimientos')
router.register(r'ordenes-compra', OrdenCompraViewSet, basename='ordenes-compra')
router.register(r'alertas', AlertaViewSet, basename='alertas')
router.register(r'reportes', ReportesViewSet, basename='reportes')
router.register(r'bi', BIViewSet, basename='bi')
router.register(r'carga-masiva', CargaMasivaViewSet, basename='carga-masiva')
router.register(r'kits', KitProcedimientoViewSet, basename='kits') # <-- Registramos la ruta /api/kits/
router.register(r'auditoria', AuditoriaViewSet, basename='auditoria')
router.register(r'conteos', ConteoFisicoViewSet, basename='conteos')

# Router anidado para los insumos de un kit: /api/kits/<kit_id>/insumos/
kit_detalle_router = SimpleRouter()
kit_detalle_router.register(r'insumos', KitDetalleViewSet, basename='kit-insumos')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/token/', CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/verify-otp/', VerifyOTPView.as_view(), name='token_verify_otp'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    # Alias semántico del paso 2 del login (mismo viewset que token/verify-otp/)
    path('api/auth/verificar-mfa/', VerifyOTPView.as_view(), name='auth_verificar_mfa'),
    # Recuperación de contraseña (wizard de 3 pasos)
    path('api/auth/recuperar/solicitar/', RecuperarSolicitarView.as_view(), name='auth_recuperar_solicitar'),
    path('api/auth/recuperar/verificar/', RecuperarVerificarView.as_view(), name='auth_recuperar_verificar'),
    path('api/auth/recuperar/restablecer/', RecuperarRestablecerView.as_view(), name='auth_recuperar_restablecer'),
    # Alta de usuarios internos (solo ADMINISTRADOR)
    path('api/auth/usuarios/registrar/', RegistrarUsuarioView.as_view(), name='auth_registrar_usuario'),
    # Mi Cuenta: perfil propio y cambio de contraseña
    path('api/auth/perfil/', PerfilUsuarioView.as_view(), name='auth_perfil'),
    path('api/auth/cambiar-password/', CambiarPasswordView.as_view(), name='auth_cambiar_password'),
    # Cierre de sesión con constancia en auditoría
    path('api/auth/logout/', LogoutView.as_view(), name='auth_logout'),
    path('api/usuario-actual/', usuario_actual_view, name='usuario_actual'),
    path('api/kits/<int:kit_id>/', include(kit_detalle_router.urls)),
    path('api/', include(router.urls)),
]
