"""
Crea (o promueve) un usuario con perfil ADMINISTRADOR.

    docker compose exec backend python manage.py crear_administrador --username admin --email admin@ejemplo.cl

La contraseña se pide por consola. Para uso no interactivo (scripts/CI) se puede
pasar con la variable de entorno DJANGO_ADMIN_PASSWORD.
"""
import getpass
import os

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from inventario.models import PerfilUsuario


class Command(BaseCommand):
    help = 'Crea o actualiza un usuario administrador (con PerfilUsuario rol ADMINISTRADOR).'

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)
        parser.add_argument('--email', required=True, help='Correo donde llegará el código OTP de inicio de sesión.')
        parser.add_argument('--nombre', default='', help='Nombre visible (opcional).')

    def handle(self, *args, **o):
        password = os.environ.get('DJANGO_ADMIN_PASSWORD')
        if not password:
            password = getpass.getpass('Contraseña: ')
            if password != getpass.getpass('Repite la contraseña: '):
                raise CommandError('Las contraseñas no coinciden.')
        user = User.objects.filter(username=o['username']).first() or User(username=o['username'])
        try:
            validate_password(password, user)
        except ValidationError as e:
            raise CommandError(' '.join(e.messages))

        creado = user.pk is None
        user.email = o['email']
        if o['nombre']:
            user.first_name = o['nombre']
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.set_password(password)
        user.save()
        PerfilUsuario.objects.update_or_create(user=user, defaults={'rol': 'ADMINISTRADOR'})
        self.stdout.write(self.style.SUCCESS(
            f"Administrador '{user.username}' {'creado' if creado else 'actualizado'}."
        ))
