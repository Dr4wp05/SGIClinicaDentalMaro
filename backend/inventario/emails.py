"""Envío de correos transaccionales con plantillas HTML corporativas.

Todas las funciones públicas devuelven ``True``/``False`` y NUNCA propagan
excepciones: una caída transitoria del SMTP no debe interrumpir el flujo de
negocio (login MFA, recuperación de contraseña, alta de usuarios).
"""

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils.html import escape, strip_tags

logger = logging.getLogger(__name__)

# Debe coincidir con OTPCode.MINUTOS_EXPIRACION
MINUTOS_OTP = 5
COLOR_PRIMARIO = '#0f766e'


_PLANTILLA = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>__TITULO__</title>
</head>
<body style="margin:0;padding:0;background-color:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0f172a;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color:#f1f5f9;padding:24px 0;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background-color:#ffffff;border-radius:16px;overflow:hidden;border:1px solid #e2e8f0;">
          <tr>
            <td style="background-color:__COLOR_PRIMARIO__;padding:20px 28px;">
              <p style="margin:0;font-size:16px;font-weight:700;color:#ffffff;letter-spacing:0.5px;">Clínica Dental Maró</p>
              <p style="margin:2px 0 0 0;font-size:11px;color:#ccfbf1;text-transform:uppercase;letter-spacing:1.2px;">Sistema de Gestión de Inventario</p>
            </td>
          </tr>
          <tr>
            <td style="padding:28px;">
              <h1 style="margin:0 0 6px 0;font-size:20px;line-height:1.3;color:#0f172a;">__TITULO__</h1>
              <p style="margin:0 0 20px 0;font-size:13px;color:#64748b;">__SUBTITULO__</p>
              __CONTENIDO__
            </td>
          </tr>
          <tr>
            <td style="padding:16px 28px 24px 28px;border-top:1px solid #e2e8f0;">
              <p style="margin:0;font-size:11px;line-height:1.5;color:#94a3b8;">
                Este es un correo automático del Sistema de Gestión de Inventario de Clínica Dental Maró.
                Si no reconoces esta actividad, contacta al administrador del sistema.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _render(titulo: str, subtitulo: str, contenido: str) -> str:
    return (
        _PLANTILLA
        .replace('__COLOR_PRIMARIO__', COLOR_PRIMARIO)
        .replace('__TITULO__', titulo)
        .replace('__SUBTITULO__', subtitulo)
        .replace('__CONTENIDO__', contenido)
    )


def _bloque_codigo(codigo: str) -> str:
    return (
        '<div style="margin:20px 0;padding:18px;text-align:center;'
        'background-color:#f0fdfa;border:1px dashed #5eead4;border-radius:12px;">'
        '<span style="font-family:\'Courier New\',monospace;font-size:30px;font-weight:700;'
        f'letter-spacing:10px;color:{COLOR_PRIMARIO};">{escape(codigo)}</span>'
        '</div>'
    )


def _fila_credencial(etiqueta: str, valor: str) -> str:
    return (
        '<tr>'
        f'<td style="padding:8px 0;font-size:12px;color:#64748b;width:40%;">{etiqueta}</td>'
        f'<td style="padding:8px 0;font-size:13px;font-weight:600;color:#0f172a;">{escape(valor)}</td>'
        '</tr>'
    )


def _enviar(asunto: str, destinatario: str, html: str) -> bool:
    """Envía un correo HTML con fallback en texto plano. Nunca lanza excepción."""
    if not destinatario:
        logger.warning('Destinatario vacío, se omite el correo: %s', asunto)
        return False
    try:
        mensaje = EmailMultiAlternatives(
            subject=asunto,
            body=strip_tags(html),
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[destinatario],
        )
        mensaje.attach_alternative(html, 'text/html')
        mensaje.send(fail_silently=False)
        return True
    except Exception as exc:  # pragma: no cover - depende del SMTP externo
        logger.error('Error enviando correo "%s" a %s: %s', asunto, destinatario, exc)
        return False


def enviar_otp_login(user, codigo: str) -> bool:
    """OTP del segundo factor de autenticación (MFA)."""
    nombre = escape(user.first_name or user.username)
    contenido = (
        f'<p style="margin:0 0 12px 0;font-size:14px;">Hola <strong>{nombre}</strong>,</p>'
        '<p style="margin:0 0 4px 0;font-size:14px;">Recibimos una solicitud de inicio de sesión '
        'en el sistema. Usa el siguiente código para completar la verificación en dos pasos:</p>'
        f'{_bloque_codigo(codigo)}'
        '<p style="margin:0;font-size:13px;color:#475569;">El código expira en '
        f'<strong>{MINUTOS_OTP} minutos</strong> y solo puede utilizarse una vez. '
        'Si no fuiste tú, ignora este mensaje y cambia tu contraseña.</p>'
    )
    html = _render(
        titulo='Código de Verificación',
        subtitulo='Verificación en dos pasos (MFA)',
        contenido=contenido,
    )
    return _enviar('[Clínica Maró] Código de Verificación', user.email, html)


def enviar_otp_recuperacion(user, codigo: str) -> bool:
    """OTP para el flujo de recuperación de contraseña."""
    nombre = escape(user.first_name or user.username)
    contenido = (
        f'<p style="margin:0 0 12px 0;font-size:14px;">Hola <strong>{nombre}</strong>,</p>'
        '<p style="margin:0 0 4px 0;font-size:14px;">Recibimos una solicitud para restablecer la '
        'contraseña de tu cuenta. Ingresa el siguiente código en la pantalla de recuperación:</p>'
        f'{_bloque_codigo(codigo)}'
        '<p style="margin:0;font-size:13px;color:#475569;">El código expira en '
        f'<strong>{MINUTOS_OTP} minutos</strong>. Si no solicitaste este cambio, '
        'puedes ignorar este correo: tu contraseña actual seguirá vigente.</p>'
    )
    html = _render(
        titulo='Recuperación de contraseña',
        subtitulo='Restablecimiento seguro de acceso',
        contenido=contenido,
    )
    return _enviar('[Clínica Maró] Recuperación de contraseña', user.email, html)


def enviar_bienvenida(user, password_temporal: str, rol: str = '') -> bool:
    """Correo de bienvenida con las credenciales iniciales del nuevo usuario."""
    nombre = escape(user.first_name or user.username)
    filas = (
        _fila_credencial('Usuario', user.username)
        + _fila_credencial('Contraseña temporal', password_temporal)
    )
    if rol:
        filas += _fila_credencial('Rol asignado', rol)

    contenido = (
        f'<p style="margin:0 0 12px 0;font-size:14px;">Hola <strong>{nombre}</strong>,</p>'
        '<p style="margin:0 0 16px 0;font-size:14px;">Te damos la bienvenida al Sistema de Gestión '
        'de Inventario de <strong>Clínica Dental Maró</strong>. Tu cuenta ha sido creada y ya puedes '
        'acceder con las siguientes credenciales iniciales:</p>'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="background-color:#f8fafc;border:1px solid #e2e8f0;border-radius:12px;padding:6px 16px;">'
        f'{filas}'
        '</table>'
        '<p style="margin:16px 0 0 0;font-size:13px;color:#475569;">Por seguridad, '
        '<strong>cambia tu contraseña</strong> desde la sección &ldquo;Mi Cuenta&rdquo; en tu primer '
        'inicio de sesión. El acceso está protegido con verificación en dos pasos (código enviado a '
        'este mismo correo).</p>'
    )
    html = _render(
        titulo='¡Bienvenido/a a Clínica Dental Maró!',
        subtitulo='Credenciales de acceso al sistema',
        contenido=contenido,
    )
    return _enviar('[Clínica Maró] Bienvenido/a - Credenciales de acceso', user.email, html)
