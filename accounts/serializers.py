from django.contrib.auth import get_user_model
from rest_framework import serializers
from django.contrib.auth.models import Group, Permission

from . import models

Usuario = get_user_model()


class RolSerializer(serializers.ModelSerializer):
    """Serializer para roles de usuario"""
    nombre = serializers.CharField(source='grupo.name', required=True)
    permisos = serializers.SerializerMethodField(read_only=True)
    permisos_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        required=False,
        help_text="Lista de IDs de permisos a asignar al rol"
    )
    usuarios_count = serializers.SerializerMethodField(read_only=True)
    fecha_creacion = serializers.DateTimeField(source='created_at', read_only=True)
    fecha_modificacion = serializers.DateTimeField(source='updated_at', read_only=True)

    class Meta:
        model = models.Rol
        fields = ['id', 'nombre', 'descripcion', 'permisos', 'permisos_ids', 'usuarios_count', 'fecha_creacion', 'fecha_modificacion']
        read_only_fields = ['id']

    def get_usuarios_count(self, obj):
        return obj.usuarios_count()

    def get_permisos(self, obj):
        """Obtener permisos detallados del rol"""
        permisos = obj.grupo.permissions.select_related('content_type').all()
        return [{
            'id': p.id,
            'codename': p.codename,
            'name': p.name,
            'content_type': {
                'id': p.content_type.id,
                'app_label': p.content_type.app_label,
                'model': p.content_type.model
            }
        } for p in permisos]

    def validate_nombre(self, value):
        """Validar que el nombre del rol sea único"""
        queryset = Group.objects.filter(name=value)
        if self.instance and self.instance.grupo:
            queryset = queryset.exclude(id=self.instance.grupo.id)
        if queryset.exists():
            raise serializers.ValidationError("Ya existe un rol con este nombre.")
        return value

    def create(self, validated_data):
        """Crear rol con grupo y permisos"""
        permisos_ids = validated_data.pop('permisos_ids', []) or validated_data.pop('permisos', [])
        nombre = validated_data.pop('nombre', None)

        # Crear el grupo
        if nombre:
            grupo = Group.objects.create(name=nombre)
        else:
            raise serializers.ValidationError("El nombre del rol es requerido")

        # Crear el rol
        rol = models.Rol.objects.create(grupo=grupo, **validated_data)

        # Asignar permisos
        if permisos_ids:
            permisos = Permission.objects.filter(id__in=permisos_ids)
            grupo.permissions.set(permisos)

        return rol

    def update(self, instance, validated_data):
        """Actualizar rol, grupo y permisos"""
        permisos_ids = validated_data.pop('permisos_ids', []) or validated_data.pop('permisos', [])
        nombre = validated_data.pop('nombre', None)

        # Actualizar grupo
        if nombre:
            instance.grupo.name = nombre
            instance.grupo.save()

        # Actualizar rol
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Actualizar permisos
        if permisos_ids is not None:  # Permite lista vacía para quitar todos los permisos
            permisos = Permission.objects.filter(id__in=permisos_ids)
            instance.grupo.permissions.set(permisos)

        return instance


class UsuarioSerializer(serializers.ModelSerializer):
    """Serializer para usuarios del sistema"""
    password = serializers.CharField(write_only=True, required=False)
    password_confirm = serializers.CharField(write_only=True, required=False)
    rol_display = serializers.SerializerMethodField(read_only=True)
    residente_info = serializers.SerializerMethodField(read_only=True)
    groups_names = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Usuario
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'telefono', 'telefono_fijo', 'fecha_nacimiento', 'estado', 'foto_perfil',
            'numero_carnet', 'ciudad_emision', 'nacionalidad',
            'nit', 'metodo_pago_preferido', 'banco_entidad',
            'password', 'password_confirm', 'is_active', 'is_staff', 'is_superuser',
            'date_joined', 'last_login', 'rol', 'rol_display', 'residente_info',
            'groups', 'groups_names', 'nombre_completo'
        ]
        read_only_fields = ['id', 'date_joined', 'last_login']
        extra_kwargs = {
            'password': {'write_only': True},
            'groups': {'required': False}
        }

    def get_rol_display(self, obj):
        return obj.rol

    def get_residente_info(self, obj):
        try:
            residente = obj.residente
            return {
                'id': residente.id,
                'nombre_completo': residente.nombre_completo,
                'residencia': residente.residencia.nombre if residente.residencia else None,
                'tipo': residente.tipo
            }
        except:
            return None

    def get_groups_names(self, obj):
        return list(obj.groups.values_list('name', flat=True))

    def validate(self, data):
        """Validar datos del usuario"""
        password = data.get('password')
        password_confirm = data.get('password_confirm')

        if password and password_confirm:
            if password != password_confirm:
                raise serializers.ValidationError("Las contraseñas no coinciden")

        # Validar email único
        email = data.get('email')
        if email:
            queryset = Usuario.objects.filter(email=email)
            if self.instance:
                queryset = queryset.exclude(pk=self.instance.pk)
            if queryset.exists():
                raise serializers.ValidationError("Ya existe un usuario con este email")

        return data

    def create(self, validated_data):
        """Crear usuario con contraseña hasheada"""
        password = validated_data.pop('password', None)
        password_confirm = validated_data.pop('password_confirm', None)
        groups_data = validated_data.pop('groups', [])

        user = super().create(validated_data)

        if password:
            user.set_password(password)
            user.save()

        # Asignar grupos
        if groups_data:
            user.groups.set(groups_data)

        return user

    def update(self, instance, validated_data):
        """Actualizar usuario"""
        password = validated_data.pop('password', None)
        password_confirm = validated_data.pop('password_confirm', None)
        groups_data = validated_data.pop('groups', [])

        # Actualizar contraseña si se proporciona
        if password:
            if password_confirm and password != password_confirm:
                raise serializers.ValidationError("Las contraseñas no coinciden")
            instance.set_password(password)

        user = super().update(instance, validated_data)

        # Actualizar grupos
        if groups_data:
            user.groups.set(groups_data)

        return user


class ResidenciaSerializer(serializers.ModelSerializer):
    """Serializer para residencias"""
    residentes_count = serializers.SerializerMethodField(read_only=True)
    mascotas_count = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = models.Residencia
        fields = [
            'id', 'nombre', 'descripcion', 'direccion', 'numero_unidad',
            'area_m2', 'estado', 'created_at', 'updated_at',
            'residentes_count', 'mascotas_count'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_residentes_count(self, obj):
        return obj.residentes.filter(estado=True).count()

    def get_mascotas_count(self, obj):
        return obj.mascotas.count()


class ResidenteSerializer(serializers.ModelSerializer):
    """Serializer para residentes"""
    usuario_info = UsuarioSerializer(source='usuario', read_only=True)
    residencia_info = ResidenciaSerializer(source='residencia', read_only=True)
    nombre_completo = serializers.CharField(read_only=True)
    mascotas_count = serializers.SerializerMethodField(read_only=True)
    edad = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = models.Residente
        fields = [
            'id', 'usuario', 'usuario_info', 'residencia', 'residencia_info',
            'nombre', 'apellido', 'cedula', 'numero_carnet', 'ciudad_emision',
            'sexo', 'fecha_nacimiento', 'nacionalidad', 'telefono', 'email',
            'tipo', 'fecha_ingreso', 'fecha_salida', 'estado',
            'created_at', 'updated_at', 'nombre_completo', 'mascotas_count', 'edad',
            'cedula_principal', 'telefono_principal', 'email_principal', 'vehiculos_count'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'fecha_ingreso']

    def get_mascotas_count(self, obj):
        return obj.mascotas.count()

    def get_edad(self, obj):
        if obj.fecha_nacimiento:
            from datetime import date
            today = date.today()
            return today.year - obj.fecha_nacimiento.year - (
                (today.month, today.day) < (obj.fecha_nacimiento.month, obj.fecha_nacimiento.day)
            )
        return None

    def get_vehiculos_count(self, obj):
        return obj.vehiculos_accounts.count()

    def validate_cedula(self, value):
        """Validar cédula única"""
        if value:
            queryset = models.Residente.objects.filter(cedula=value)
            if self.instance:
                queryset = queryset.exclude(pk=self.instance.pk)
            if queryset.exists():
                raise serializers.ValidationError("Ya existe un residente con esta cédula")
        return value

    def validate_email(self, value):
        """Validar email único"""
        if value:
            queryset = models.Residente.objects.filter(email=value)
            if self.instance:
                queryset = queryset.exclude(pk=self.instance.pk)
            if queryset.exists():
                raise serializers.ValidationError("Ya existe un residente con este email")
        return value

    def create(self, validated_data):
        """Crear residente con validaciones adicionales"""
        usuario_data = validated_data.pop('usuario', None)

        residente = super().create(validated_data)

        # Si se proporciona usuario, crear o actualizar
        if usuario_data:
            # Aquí podríamos crear un usuario si es necesario
            pass

        return residente


class MascotaSerializer(serializers.ModelSerializer):
    """Serializer para mascotas"""
    residencia_info = ResidenciaSerializer(source='residencia', read_only=True)
    residente_info = ResidenteSerializer(source='residente', read_only=True)

    class Meta:
        model = models.Mascota
        fields = [
            'id', 'residencia', 'residencia_info', 'residente', 'residente_info',
            'nombre', 'especie', 'raza', 'edad', 'descripcion', 'foto',
            'vacunas_al_dia', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# Serializers para operaciones específicas
class UsuarioCreateSerializer(serializers.ModelSerializer):
    """Serializer simplificado para creación de usuarios"""
    password = serializers.CharField(write_only=True)
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = Usuario
        fields = [
            'username', 'email', 'first_name', 'last_name',
            'telefono', 'password', 'password_confirm', 'groups'
        ]

    def validate(self, data):
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError("Las contraseñas no coinciden")
        return data

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        password = validated_data.pop('password')
        user = super().create(validated_data)
        user.set_password(password)
        user.save()
        return user


class ResidenteCreateSerializer(serializers.ModelSerializer):
    """Serializer para crear residente con usuario opcional"""
    usuario = UsuarioCreateSerializer(required=False)

    class Meta:
        model = models.Residente
        fields = [
            'usuario', 'residencia', 'nombre', 'apellido', 'cedula',
            'sexo', 'fecha_nacimiento', 'telefono', 'email', 'tipo'
        ]

    def create(self, validated_data):
        usuario_data = validated_data.pop('usuario', None)

        if usuario_data:
            # Crear usuario primero
            usuario_serializer = UsuarioCreateSerializer(data=usuario_data)
            usuario_serializer.is_valid(raise_exception=True)
            usuario = usuario_serializer.save()
            validated_data['usuario'] = usuario

        return super().create(validated_data)


class UsuarioProfileSerializer(serializers.ModelSerializer):
    """Serializer para perfil de usuario (solo lectura/actualización básica)"""
    residente_info = serializers.SerializerMethodField(read_only=True)
    rol_display = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Usuario
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'telefono', 'fecha_nacimiento', 'foto_perfil', 'rol_display', 'residente_info',
            'is_active', 'date_joined', 'last_login'
        ]
        read_only_fields = ['id', 'username', 'is_active', 'date_joined', 'last_login']

    def get_residente_info(self, obj):
        try:
            residente = obj.residente
            return {
                'id': residente.id,
                'nombre_completo': residente.nombre_completo,
                'residencia': residente.residencia.nombre if residente.residencia else None,
                'tipo': residente.tipo
            }
        except:
            return None

    def get_rol_display(self, obj):
        return obj.rol


class BitacoraSerializer(serializers.ModelSerializer):
    """Serializer para registros de bitácora"""
    usuario_info = serializers.SerializerMethodField(read_only=True)
    tiempo_transcurrido = serializers.SerializerMethodField(read_only=True)
    objeto_url = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = models.Bitacora
        fields = [
            'id', 'usuario', 'usuario_info', 'accion', 'modelo', 'objeto_id',
            'descripcion', 'datos_anteriores', 'datos_nuevos', 'ip_address',
            'user_agent', 'url', 'metodo_http', 'exito', 'duracion_ms',
            'session_id', 'created_at', 'updated_at', 'tiempo_transcurrido',
            'objeto_url'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_usuario_info(self, obj):
        if obj.usuario:
            return {
                'id': obj.usuario.id,
                'username': obj.usuario.username,
                'nombre_completo': f"{obj.usuario.first_name} {obj.usuario.last_name}".strip(),
                'rol': obj.usuario.rol
            }
        return None

    def get_tiempo_transcurrido(self, obj):
        from django.utils import timezone
        now = timezone.now()
        diff = now - obj.created_at

        if diff.days > 0:
            return f"Hace {diff.days} día{'s' if diff.days > 1 else ''}"
        elif diff.seconds >= 3600:
            hours = diff.seconds // 3600
            return f"Hace {hours} hora{'s' if hours > 1 else ''}"
        elif diff.seconds >= 60:
            minutes = diff.seconds // 60
            return f"Hace {minutes} minuto{'s' if minutes > 1 else ''}"
        else:
            return f"Hace {diff.seconds} segundo{'s' if diff.seconds != 1 else ''}"

    def get_objeto_url(self, obj):
        return obj.objeto_url


class BitacoraCreateSerializer(serializers.ModelSerializer):
    """Serializer para crear registros de bitácora manualmente"""

    class Meta:
        model = models.Bitacora
        fields = [
            'usuario', 'accion', 'modelo', 'objeto_id', 'descripcion',
            'datos_anteriores', 'datos_nuevos', 'ip_address', 'user_agent',
            'url', 'metodo_http', 'exito', 'duracion_ms', 'session_id'
        ]

    def create(self, validated_data):
        # Asegurar que created_at se establece correctamente
        return super().create(validated_data)


class BitacoraStatsSerializer(serializers.Serializer):
    """Serializer para estadísticas de bitácora"""
    total_registros = serializers.IntegerField()
    registros_hoy = serializers.IntegerField()
    registros_semana = serializers.IntegerField()
    registros_mes = serializers.IntegerField()
    acciones_mas_comunes = serializers.DictField()
    usuarios_mas_activos = serializers.ListField()
    modelos_mas_afectados = serializers.DictField()
    tasa_exito = serializers.FloatField()
    tiempo_promedio_respuesta = serializers.FloatField()


class PasswordResetRequestSerializer(serializers.Serializer):
    """Serializer para solicitud de reset de contraseña"""
    email = serializers.EmailField(required=True)

    def validate_email(self, value):
        """Validar que el email existe en el sistema"""
        try:
            user = Usuario.objects.get(email=value, is_active=True)
        except Usuario.DoesNotExist:
            raise serializers.ValidationError("No existe una cuenta con este correo electrónico.")
        return value


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Serializer para confirmación de reset de contraseña"""
    token = serializers.CharField(required=True)
    password = serializers.CharField(required=True, min_length=8)
    password_confirm = serializers.CharField(required=True)

    def validate_token(self, value):
        """Validar que el token existe y es válido"""
        try:
            reset_token = models.PasswordResetToken.objects.get(
                token=value,
                used=False
            )
            if reset_token.is_expired():
                raise serializers.ValidationError("El token ha expirado.")
        except models.PasswordResetToken.DoesNotExist:
            raise serializers.ValidationError("Token inválido.")
        return value

    def validate(self, data):
        """Validar que las contraseñas coincidan"""
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError({
                'password_confirm': 'Las contraseñas no coinciden.'
            })
        return data

class VehiculoSerializer(serializers.ModelSerializer):
    """Serializer para vehículos"""
    residente_info = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = models.Vehiculo
        fields = [
            'id', 'residente', 'residente_info', 'placa', 'marca', 'modelo',
            'color', 'anio', 'descripcion', 'estado', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_residente_info(self, obj):
        return {
            'id': obj.residente.id,
            'nombre_completo': obj.residente.nombre_completo,
            'residencia': obj.residente.residencia.numero_unidad
        }

    def validate_placa(self, value):
        """Validar placa única"""
        if value:
            queryset = models.Vehiculo.objects.filter(placa__iexact=value)
            if self.instance:
                queryset = queryset.exclude(pk=self.instance.pk)
            if queryset.exists():
                raise serializers.ValidationError("Ya existe un vehículo con esta placa.")
        return value