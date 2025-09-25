from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth import get_user_model

Usuario = get_user_model()


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Serializer personalizado para obtener tokens JWT con información adicional del usuario"""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # Agregar información adicional al token
        token['username'] = user.username
        token['email'] = user.email
        token['first_name'] = user.first_name
        token['last_name'] = user.last_name
        token['rol'] = user.rol or 'RESIDENTE'  # Default role if not assigned to any group
        token['is_staff'] = user.is_staff
        token['is_superuser'] = user.is_superuser

        return token

    def validate(self, attrs):
        data = super().validate(attrs)

        # Agregar información del usuario a la respuesta
        user = self.user
        data['user'] = {
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'rol': user.rol or 'RESIDENTE',  # Default role if not assigned to any group
            'is_staff': user.is_staff,
            'is_superuser': user.is_superuser,
            'telefono': user.telefono if hasattr(user, 'telefono') else None,
            'foto_perfil': user.foto_perfil.url if hasattr(user, 'foto_perfil') and user.foto_perfil else None,
        }

        return data