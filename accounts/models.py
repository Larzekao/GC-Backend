from django.contrib.auth.models import AbstractUser, Group, Permission
from django.db import models

# admin admin123
# admin12@gmail.com
# mantenimiento@example.com
# vigilante@example.com
# test123_password


class TimestampedModel(models.Model):
    """Modelo base para auditoría de fechas"""
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Rol(models.Model):
    grupo = models.OneToOneField(Group, on_delete=models.CASCADE, related_name="rol")
    descripcion = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Rol'
        verbose_name_plural = 'Roles'

    def __str__(self):
        return self.nombre

    @property
    def nombre(self):
        """Obtener nombre del grupo"""
        return self.grupo.name

    @property
    def permisos(self):
        """Obtener permisos del grupo como lista de codenames"""
        return list(self.grupo.permissions.values_list('codename', flat=True))

    def agregar_permiso(self, permiso):
        """Agregar un permiso al rol"""
        self.grupo.permissions.add(permiso)

    def quitar_permiso(self, permiso):
        """Quitar un permiso del rol"""
        self.grupo.permissions.remove(permiso)

    def tiene_permiso(self, codename):
        """Verificar si el rol tiene un permiso específico"""
        return self.grupo.permissions.filter(codename=codename).exists()

    def usuarios_count(self):
        """Contar usuarios con este rol"""
        return self.grupo.user_set.count()


class Usuario(AbstractUser):
    """Usuario personalizado del sistema con información completa"""
    # Datos de contacto básicos (heredados de AbstractUser: username, email, first_name, last_name)
    telefono = models.CharField(max_length=30, blank=True, help_text="Número de celular principal")
    telefono_fijo = models.CharField(max_length=30, blank=True, help_text="Teléfono fijo opcional")

    # Estado y configuración
    estado = models.BooleanField(default=True, help_text="Usuario activo en el sistema")
    foto_perfil = models.ImageField(upload_to='perfiles/', blank=True, null=True)

    # Identificación adicional
    numero_carnet = models.CharField(max_length=20, blank=True, help_text="Número de carnet de identidad")
    ciudad_emision = models.CharField(max_length=50, blank=True, help_text="Ciudad/Departamento de emisión (ej. SC, LP, CB)")
    nacionalidad = models.CharField(max_length=50, default='boliviana', help_text="Nacionalidad del usuario")
    fecha_nacimiento = models.DateField(blank=True, null=True, help_text="Fecha de nacimiento del usuario")

    # Datos financieros
    nit = models.CharField(max_length=20, blank=True, help_text="NIT para facturación")
    metodo_pago_preferido = models.CharField(max_length=50, blank=True, choices=[
        ('transferencia', 'Transferencia bancaria'),
        ('qr', 'Código QR'),
        ('efectivo', 'Efectivo'),
        ('debito_automatico', 'Débito automático'),
    ], help_text="Método de pago preferido")
    banco_entidad = models.CharField(max_length=100, blank=True, help_text="Banco o entidad financiera")

    REQUIRED_FIELDS = ['email']

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'

    @property
    def rol(self):
        return self.groups.first().name if self.groups.exists() else None

    @property
    def nombre_completo(self):
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self):
        return f"{self.username} - {self.nombre_completo or self.email}"


class PasswordResetToken(TimestampedModel):
    """Token para recuperación de contraseña"""
    user = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='password_reset_tokens')
    token = models.CharField(max_length=255, unique=True)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Token de Reset de Contraseña'
        verbose_name_plural = 'Tokens de Reset de Contraseña'
        ordering = ['-created_at']

    def __str__(self):
        return f"Reset token for {self.user.username}"

    def is_expired(self):
        """Verificar si el token ha expirado"""
        from django.utils import timezone
        return timezone.now() > self.expires_at

    def is_valid(self):
        """Verificar si el token es válido"""
        return not self.used and not self.is_expired()


class Residencia(TimestampedModel):
    """Residencias dentro del condominio"""
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    direccion = models.CharField(max_length=255)
    numero_unidad = models.CharField(max_length=20, unique=True)  # Apartamento/casa
    area_m2 = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    estado = models.CharField(max_length=20, choices=[
        ('habitada', 'Habitada'),
        ('vacía', 'Vacía'),
        ('mantenimiento', 'En Mantenimiento')
    ], default='habitada')

    class Meta:
        verbose_name = 'Residencia'
        verbose_name_plural = 'Residencias'
        ordering = ['numero_unidad']

    def __str__(self):
        return f"{self.numero_unidad} - {self.nombre}"


class Residente(TimestampedModel):
    """Residentes del condominio con información completa"""
    TIPOS = [
        ('propietario', 'Propietario'),
        ('inquilino', 'Inquilino'),
        ('familiar', 'Familiar'),
        ('personal_seguridad', 'Personal de Seguridad'),
        ('personal_mantenimiento', 'Personal de Mantenimiento'),
        ('otro', 'Otro'),
    ]

    # Relaciones
    usuario = models.OneToOneField(Usuario, on_delete=models.CASCADE, related_name='residente', blank=True, null=True)
    residencia = models.ForeignKey(Residencia, on_delete=models.CASCADE, related_name='residentes')

    # Identificación personal (solo si no tiene usuario asociado)
    nombre = models.CharField(max_length=150, blank=True)
    apellido = models.CharField(max_length=150, blank=True)
    cedula = models.CharField(max_length=20, unique=True, blank=True)
    numero_carnet = models.CharField(max_length=20, blank=True, help_text="Número de carnet (si diferente a cédula)")
    ciudad_emision = models.CharField(max_length=50, blank=True, help_text="Ciudad/Departamento de emisión")

    # Datos personales
    sexo = models.CharField(max_length=10, choices=[('M', 'Masculino'), ('F', 'Femenino'), ('O', 'Otro')], blank=True)
    fecha_nacimiento = models.DateField(blank=True, null=True)
    nacionalidad = models.CharField(max_length=50, default='boliviana')

    # Contacto adicional (si no tiene usuario)
    telefono = models.CharField(max_length=30, blank=True, help_text="Teléfono adicional")
    email = models.EmailField(blank=True, help_text="Email adicional")

    # Datos del condominio
    tipo = models.CharField(max_length=25, choices=TIPOS, default='otro')
    fecha_ingreso = models.DateField(auto_now_add=True)
    fecha_salida = models.DateField(blank=True, null=True, help_text="Fecha de salida (para inquilinos)")

    # Estado
    estado = models.BooleanField(default=True, help_text="Residente activo")

    class Meta:
        verbose_name = 'Residente'
        verbose_name_plural = 'Residentes'
        ordering = ['apellido', 'nombre']

    def __str__(self):
        if self.usuario:
            return f"{self.usuario.nombre_completo} - {self.residencia.numero_unidad}"
        return f"{self.nombre_completo} - {self.residencia.numero_unidad}"

    @property
    def nombre_completo(self):
        if self.usuario:
            return self.usuario.nombre_completo
        return f"{self.nombre} {self.apellido}".strip()

    @property
    def cedula_principal(self):
        """Obtener cédula principal (del usuario o del residente)"""
        if self.usuario and self.usuario.numero_carnet:
            return self.usuario.numero_carnet
        return self.cedula or self.numero_carnet

    @property
    def telefono_principal(self):
        """Obtener teléfono principal"""
        if self.usuario:
            return self.usuario.telefono
        return self.telefono

    @property
    def email_principal(self):
        """Obtener email principal"""
        if self.usuario:
            return self.usuario.email
        return self.email


class Vehiculo(TimestampedModel):
    """Vehículos registrados en el condominio"""
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='vehiculos_accounts')
    placa = models.CharField(max_length=20, unique=True, help_text="Placa del vehículo")
    marca = models.CharField(max_length=50, blank=True)
    modelo = models.CharField(max_length=50, blank=True)
    color = models.CharField(max_length=30, blank=True)
    anio = models.PositiveIntegerField(blank=True, null=True, help_text="Año del vehículo")
    descripcion = models.TextField(blank=True, help_text="Descripción adicional")
    estado = models.BooleanField(default=True, help_text="Vehículo activo")

    class Meta:
        verbose_name = 'Vehículo'
        verbose_name_plural = 'Vehículos'
        ordering = ['placa']

    def __str__(self):
        return f"{self.placa} - {self.marca} {self.modelo}".strip()


class Mascota(TimestampedModel):
    """Mascotas de los residentes"""
    residencia = models.ForeignKey(Residencia, on_delete=models.CASCADE, related_name='mascotas')
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='mascotas', null=True, blank=True)
    nombre = models.CharField(max_length=100)
    especie = models.CharField(max_length=50, blank=True)  # Perro, Gato, etc.
    raza = models.CharField(max_length=100, blank=True)
    edad = models.PositiveIntegerField(null=True, blank=True)
    descripcion = models.TextField(blank=True)
    foto = models.ImageField(upload_to='mascotas/', blank=True, null=True)
    vacunas_al_dia = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Mascota'
        verbose_name_plural = 'Mascotas'

    def __str__(self):
        return f"{self.nombre} ({self.especie})"


class Bitacora(TimestampedModel):
    """Bitácora de auditoría para registrar todas las acciones de los usuarios"""

    ACCIONES = [
        ('CREATE', 'Crear'),
        ('UPDATE', 'Actualizar'),
        ('DELETE', 'Eliminar'),
        ('LOGIN', 'Inicio de sesión'),
        ('LOGOUT', 'Cierre de sesión'),
        ('VIEW', 'Visualizar'),
        ('EXPORT', 'Exportar'),
        ('IMPORT', 'Importar'),
        ('ACTIVATE', 'Activar'),
        ('DEACTIVATE', 'Desactivar'),
        ('CHANGE_PASSWORD', 'Cambiar contraseña'),
        ('RESET_PASSWORD', 'Restablecer contraseña'),
        ('PERMISSION_CHANGE', 'Cambio de permisos'),
        ('BULK_ACTION', 'Acción masiva'),
        ('API_ACCESS', 'Acceso API'),
        ('ERROR', 'Error'),
        ('OTHER', 'Otra acción'),
    ]

    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bitacora_acciones',
        help_text="Usuario que realizó la acción"
    )

    accion = models.CharField(
        max_length=20,
        choices=ACCIONES,
        help_text="Tipo de acción realizada"
    )

    modelo = models.CharField(
        max_length=100,
        blank=True,
        help_text="Modelo afectado (ej: Usuario, Residencia, etc.)"
    )

    objeto_id = models.CharField(
        max_length=50,
        blank=True,
        help_text="ID del objeto afectado"
    )

    descripcion = models.TextField(
        help_text="Descripción detallada de la acción"
    )

    datos_anteriores = models.JSONField(
        null=True,
        blank=True,
        help_text="Datos antes del cambio (para updates)"
    )

    datos_nuevos = models.JSONField(
        null=True,
        blank=True,
        help_text="Datos después del cambio (para creates/updates)"
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text="Dirección IP del usuario"
    )

    user_agent = models.TextField(
        blank=True,
        help_text="User agent del navegador/dispositivo"
    )

    url = models.URLField(
        blank=True,
        help_text="URL donde se realizó la acción"
    )

    metodo_http = models.CharField(
        max_length=10,
        blank=True,
        help_text="Método HTTP usado (GET, POST, PUT, DELETE)"
    )

    exito = models.BooleanField(
        default=True,
        help_text="Si la acción fue exitosa"
    )

    duracion_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Duración de la acción en milisegundos"
    )

    session_id = models.CharField(
        max_length=100,
        blank=True,
        help_text="ID de la sesión del usuario"
    )

    class Meta:
        verbose_name = 'Registro de Bitácora'
        verbose_name_plural = 'Bitácora de Auditoría'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['usuario', '-created_at']),
            models.Index(fields=['accion', '-created_at']),
            models.Index(fields=['modelo', '-created_at']),
            models.Index(fields=['exito', '-created_at']),
            models.Index(fields=['ip_address']),
        ]

    def __str__(self):
        usuario_str = self.usuario.username if self.usuario else "Sistema"
        return f"{usuario_str} - {self.accion} - {self.created_at.strftime('%Y-%m-%d %H:%M:%S')}"

    @property
    def objeto_url(self):
        """Genera URL para acceder al objeto si existe"""
        if self.modelo and self.objeto_id:
            # Aquí podríamos mapear modelos a sus URLs
            return f"/admin/{self.modelo.lower()}/{self.objeto_id}/"
        return None

    @classmethod
    def registrar_accion(cls, usuario=None, accion='', modelo='', objeto_id='',
                        descripcion='', datos_anteriores=None, datos_nuevos=None,
                        ip_address=None, user_agent='', url='', metodo_http='',
                        exito=True, duracion_ms=None, session_id=''):
        """
        Método de clase para registrar una acción en la bitácora de forma sencilla
        """
        try:
            cls.objects.create(
                usuario=usuario,
                accion=accion,
                modelo=modelo,
                objeto_id=str(objeto_id) if objeto_id else '',
                descripcion=descripcion,
                datos_anteriores=datos_anteriores,
                datos_nuevos=datos_nuevos,
                ip_address=ip_address,
                user_agent=user_agent[:500] if user_agent else '',  # Limitar longitud
                url=url[:200] if url else '',  # Limitar longitud
                metodo_http=metodo_http,
                exito=exito,
                duracion_ms=duracion_ms,
                session_id=session_id
            )
        except Exception as e:
            # Si falla el registro en bitácora, no queremos que rompa la aplicación
            # Podríamos loguear el error en los logs del sistema
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Error registrando en bitácora: {e}")


class BitacoraManager:
    """Manager para facilitar el registro de acciones en bitácora"""

    @staticmethod
    def log_create(user, model_name, obj, description="", ip_address=None, user_agent="", url="", method="POST"):
        """Registra creación de objeto"""
        Bitacora.registrar_accion(
            usuario=user,
            accion='CREATE',
            modelo=model_name,
            objeto_id=str(obj.pk),
            descripcion=description or f"Creó {model_name}: {str(obj)}",
            datos_nuevos=BitacoraManager._serialize_object(obj),
            ip_address=ip_address,
            user_agent=user_agent,
            url=url,
            metodo_http=method
        )

    @staticmethod
    def log_update(user, model_name, obj, old_data=None, description="", ip_address=None, user_agent="", url="", method="PUT"):
        """Registra actualización de objeto"""
        Bitacora.registrar_accion(
            usuario=user,
            accion='UPDATE',
            modelo=model_name,
            objeto_id=str(obj.pk),
            descripcion=description or f"Actualizó {model_name}: {str(obj)}",
            datos_anteriores=old_data,
            datos_nuevos=BitacoraManager._serialize_object(obj),
            ip_address=ip_address,
            user_agent=user_agent,
            url=url,
            metodo_http=method
        )

    @staticmethod
    def log_delete(user, model_name, obj_id, obj_str="", description="", ip_address=None, user_agent="", url="", method="DELETE"):
        """Registra eliminación de objeto"""
        Bitacora.registrar_accion(
            usuario=user,
            accion='DELETE',
            modelo=model_name,
            objeto_id=str(obj_id),
            descripcion=description or f"Eliminó {model_name}: {obj_str}",
            ip_address=ip_address,
            user_agent=user_agent,
            url=url,
            metodo_http=method
        )

    @staticmethod
    def log_login(user, ip_address=None, user_agent="", session_id=""):
        """Registra inicio de sesión"""
        Bitacora.registrar_accion(
            usuario=user,
            accion='LOGIN',
            descripcion=f"Inicio de sesión exitoso",
            ip_address=ip_address,
            user_agent=user_agent,
            session_id=session_id
        )

    @staticmethod
    def log_logout(user, ip_address=None, session_id=""):
        """Registra cierre de sesión"""
        Bitacora.registrar_accion(
            usuario=user,
            accion='LOGOUT',
            descripcion=f"Cierre de sesión",
            ip_address=ip_address,
            session_id=session_id
        )

    @staticmethod
    def log_view(user, model_name, obj_id, description="", ip_address=None, user_agent="", url="", method="GET"):
        """Registra visualización de objeto"""
        Bitacora.registrar_accion(
            usuario=user,
            accion='VIEW',
            modelo=model_name,
            objeto_id=str(obj_id),
            descripcion=description or f"Visualizó {model_name}",
            ip_address=ip_address,
            user_agent=user_agent,
            url=url,
            metodo_http=method
        )

    @staticmethod
    def log_error(user, description, ip_address=None, user_agent="", url="", method=""):
        """Registra error del sistema"""
        Bitacora.registrar_accion(
            usuario=user,
            accion='ERROR',
            descripcion=description,
            ip_address=ip_address,
            user_agent=user_agent,
            url=url,
            metodo_http=method,
            exito=False
        )

    @staticmethod
    def _serialize_object(obj):
        """Serializa un objeto de modelo a diccionario para almacenar en JSON"""
        if not obj:
            return None

        try:
            # Intentar usar el método to_dict si existe, sino usar __dict__
            if hasattr(obj, 'to_dict'):
                return obj.to_dict()
            else:
                data = {}
                for field in obj._meta.fields:
                    value = getattr(obj, field.name)
                    # Convertir valores no serializables a formas JSON-friendly
                    from datetime import datetime, date
                    from decimal import Decimal
                    import uuid

                    if value is None:
                        data[field.name] = None
                    elif hasattr(value, 'url'):
                        # FieldFile / ImageFieldFile etc.
                        try:
                            data[field.name] = value.url
                        except Exception:
                            data[field.name] = str(value)
                    elif hasattr(value, 'pk') and not isinstance(value, (str, int, float)):
                        # Relaciones a otros modelos -> usar str() del objeto
                        data[field.name] = str(value)
                    elif isinstance(value, (list, tuple)):
                        data[field.name] = list(value)
                    elif isinstance(value, (datetime, date)):
                        data[field.name] = value.isoformat()
                    elif isinstance(value, Decimal):
                        data[field.name] = str(value)
                    elif isinstance(value, uuid.UUID):
                        data[field.name] = str(value)
                    else:
                        data[field.name] = value
                return data
        except Exception:
            return str(obj)
