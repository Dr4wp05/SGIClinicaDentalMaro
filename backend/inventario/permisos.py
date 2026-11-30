"""Permisos por rol reutilizables en las vistas de inventario."""
from rest_framework.permissions import BasePermission


def rol_de(user):
    if not (user and user.is_authenticated):
        return None
    if user.is_superuser:
        return 'ADMINISTRADOR'
    perfil = getattr(user, 'perfil', None)
    return perfil.rol if perfil else None


class EsAdministrador(BasePermission):
    """Permite el acceso únicamente a usuarios con rol ADMINISTRADOR o superuser."""
    message = 'Solo un administrador puede realizar esta acción.'

    def has_permission(self, request, view):
        return rol_de(request.user) == 'ADMINISTRADOR'


class EsGestorInventario(BasePermission):
    """Operaciones de bodega: ADMINISTRADOR o BODEGA."""
    message = 'Solo administración o bodega pueden realizar esta acción.'

    def has_permission(self, request, view):
        return rol_de(request.user) in ('ADMINISTRADOR', 'BODEGA')
