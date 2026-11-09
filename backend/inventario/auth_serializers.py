"""Serializers exclusivos de los flujos de autenticación (recuperación y alta)."""

from rest_framework import serializers

ROLES_VALIDOS = ['ADMINISTRADOR', 'BODEGA', 'DENTISTA', 'ASISTENTE']


class RecuperarSolicitarSerializer(serializers.Serializer):
    email = serializers.EmailField()


class RecuperarVerificarSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(min_length=6, max_length=6)


class RecuperarRestablecerSerializer(serializers.Serializer):
    reset_token = serializers.CharField()
    password = serializers.CharField(min_length=8, write_only=True)
    password_confirm = serializers.CharField(min_length=8, write_only=True)

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError(
                {'password_confirm': 'Las contraseñas no coinciden.'}
            )
        return attrs


class RegistroUsuarioSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    rol = serializers.ChoiceField(choices=ROLES_VALIDOS, default='ASISTENTE')
    password = serializers.CharField(
        required=False, allow_blank=True, min_length=8, write_only=True
    )
