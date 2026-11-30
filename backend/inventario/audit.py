"""
Auditoría unificada del sistema (Etapa 4.3).

Centraliza el registro de eventos sobre el modelo inmutable
``RegistroAuditoria``:

- ``registrar_log``: helper genérico que extrae IP y User-Agent del request.
- ``AuditoriaAccesoMixin``: mixin reutilizable para ViewSets que desean
  dejar constancia (categoría ``MONITOREO``) del acceso a un módulo.

Por diseño, ninguna de estas funciones propaga excepciones: un fallo en la
bitácora nunca debe interrumpir la operación principal del usuario.
"""
import logging

from .models import RegistroAuditoria

logger = logging.getLogger(__name__)


def _extraer_ip(request):
    """Devuelve la IP del cliente considerando proxies (X-Forwarded-For)."""
    if request is None:
        return None
    x_forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded:
        return x_forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR') or None


def _componer_detalle(request, detalle):
    """Anexa el User-Agent al detalle (truncado a 250 caracteres)."""
    detalle = (detalle or '').strip()
    if request is None:
        return detalle or None
    user_agent = (request.META.get('HTTP_USER_AGENT') or '').strip()
    if not user_agent:
        return detalle or None
    sufijo = f'UA: {user_agent[:250]}'
    return f'{detalle} | {sufijo}' if detalle else sufijo


def registrar_log(categoria, accion, usuario=None, detalle='', resultado='EXITO', request=None):
    """
    Crea un ``RegistroAuditoria`` con los datos del evento.

    :param categoria: una de las claves de ``RegistroAuditoria.CATEGORIAS``.
    :param accion: texto corto que describe el evento.
    :param usuario: instancia de ``User`` (o ``None`` para eventos del sistema).
    :param detalle: contexto adicional del evento.
    :param resultado: ``'EXITO'`` o ``'ERROR'``.
    :param request: request HTTP para extraer IP y User-Agent.
    :return: el registro creado o ``None`` si algo falló.
    """
    try:
        return RegistroAuditoria.objects.create(
            categoria=categoria,
            accion=accion,
            usuario=usuario if getattr(usuario, 'pk', None) else None,
            detalle=_componer_detalle(request, detalle),
            resultado=resultado,
            ip=_extraer_ip(request),
        )
    except Exception:  # pragma: no cover - defensivo
        logger.exception(
            'No se pudo registrar el evento de auditoría (%s / %s)', categoria, accion
        )
        return None


class AuditoriaAccesoMixin:
    """
    Mixin para ViewSets: registra en categoría ``MONITOREO`` el acceso al
    módulo (acción ``list``).

    La clase que herede debe declarar el atributo ``modulo_auditoria`` con
    un nombre legible (p. ej. ``'Insumos'``). Si es ``None`` no se registra.
    """
    modulo_auditoria = None

    def list(self, request, *args, **kwargs):
        if self.modulo_auditoria:
            usuario = request.user if request.user.is_authenticated else None
            registrar_log(
                'MONITOREO',
                f'Acceso al módulo {self.modulo_auditoria}',
                usuario=usuario,
                detalle=f'{request.method} {request.path}',
                request=request,
            )
        return super().list(request, *args, **kwargs)
