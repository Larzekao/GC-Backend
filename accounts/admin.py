from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from django.utils.html import format_html
from django.urls import reverse

from . import models


@admin.register(models.Rol)
class RolAdmin(admin.ModelAdmin):
    """Admin para roles"""
    list_display = ['nombre', 'descripcion', 'usuarios_count']
    search_fields = ['grupo__name', 'descripcion']
    ordering = ['grupo__name']

    def usuarios_count(self, obj):
        count = obj.usuarios.count()
        return format_html('<b>{}</b>', count)
    usuarios_count.short_description = 'Usuarios'


class UsuarioInline(admin.StackedInline):
    """Inline para mostrar residente en usuario"""
    model = models.Residente
    can_delete = False
    verbose_name_plural = 'Información de Residente'
    fk_name = 'usuario'
    fields = ['residencia', 'nombre', 'apellido', 'cedula', 'tipo', 'estado']
    readonly_fields = ['residencia', 'nombre', 'apellido', 'cedula', 'tipo', 'estado']


@admin.register(models.Usuario)
class UsuarioAdmin(UserAdmin):
    """Admin personalizado para usuarios"""
    list_display = [
        'username', 'email', 'first_name', 'last_name',
        'telefono', 'rol_display', 'is_active', 'is_staff', 'date_joined'
    ]
    list_filter = ['is_active', 'is_staff', 'is_superuser', 'groups', 'date_joined']
    search_fields = ['username', 'email', 'first_name', 'last_name', 'telefono']
    ordering = ['username']

    fieldsets = UserAdmin.fieldsets + (
        ('Información Adicional', {
            'fields': ('telefono', 'estado', 'foto_perfil')
        }),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Información Adicional', {
            'fields': ('email', 'telefono', 'foto_perfil', 'groups')
        }),
    )

    inlines = [UsuarioInline]

    def rol_display(self, obj):
        return obj.rol or 'Sin rol asignado'
    rol_display.short_description = 'Rol'

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('groups')


class ResidenteInline(admin.TabularInline):
    """Inline para residentes en residencia"""
    model = models.Residente
    extra = 0
    fields = ['usuario', 'nombre', 'apellido', 'tipo', 'telefono', 'email', 'estado']
    readonly_fields = ['usuario', 'nombre', 'apellido', 'tipo']
    can_delete = True


@admin.register(models.Residencia)
class ResidenciaAdmin(admin.ModelAdmin):
    """Admin para residencias"""
    list_display = [
        'numero_unidad', 'nombre', 'direccion', 'estado',
        'residentes_count', 'mascotas_count', 'area_m2'
    ]
    list_filter = ['estado']
    search_fields = ['numero_unidad', 'nombre', 'direccion']
    ordering = ['numero_unidad']
    inlines = [ResidenteInline]

    fieldsets = (
        ('Información Básica', {
            'fields': ('numero_unidad', 'nombre', 'descripcion', 'direccion')
        }),
        ('Características', {
            'fields': ('area_m2', 'estado')
        }),
        ('Auditoría', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    readonly_fields = ['created_at', 'updated_at']

    def residentes_count(self, obj):
        count = obj.residentes.filter(estado=True).count()
        url = reverse('admin:accounts_residente_changelist') + f'?residencia__id__exact={obj.id}'
        return format_html('<a href="{}"><b>{}</b></a>', url, count)
    residentes_count.short_description = 'Residentes Activos'

    def mascotas_count(self, obj):
        count = obj.mascotas.count()
        url = reverse('admin:accounts_mascota_changelist') + f'?residencia__id__exact={obj.id}'
        return format_html('<a href="{}"><b>{}</b></a>', url, count)
    mascotas_count.short_description = 'Mascotas'


class MascotaInline(admin.TabularInline):
    """Inline para mascotas en residente"""
    model = models.Mascota
    extra = 0
    fields = ['nombre', 'especie', 'raza', 'edad', 'vacunas_al_dia']
    readonly_fields = ['nombre', 'especie', 'raza']
    can_delete = True


@admin.register(models.Residente)
class ResidenteAdmin(admin.ModelAdmin):
    """Admin para residentes"""
    list_display = [
        'nombre_completo', 'cedula', 'residencia_link',
        'tipo', 'telefono', 'email', 'estado', 'fecha_ingreso'
    ]
    list_filter = ['tipo', 'estado', 'sexo', 'residencia', 'fecha_ingreso']
    search_fields = ['nombre', 'apellido', 'cedula', 'email', 'telefono']
    ordering = ['apellido', 'nombre']
    inlines = [MascotaInline]

    fieldsets = (
        ('Información Personal', {
            'fields': ('usuario', 'nombre', 'apellido', 'cedula', 'sexo', 'fecha_nacimiento')
        }),
        ('Información de Residencia', {
            'fields': ('residencia', 'tipo', 'fecha_ingreso', 'estado')
        }),
        ('Contacto', {
            'fields': ('telefono', 'email')
        }),
        ('Auditoría', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    readonly_fields = ['created_at', 'updated_at', 'fecha_ingreso']

    def residencia_link(self, obj):
        if obj.residencia:
            url = reverse('admin:accounts_residencia_change', args=[obj.residencia.id])
            return format_html('<a href="{}">{}</a>', url, obj.residencia.numero_unidad)
        return '-'
    residencia_link.short_description = 'Residencia'
    residencia_link.admin_order_field = 'residencia__numero_unidad'

    def nombre_completo(self, obj):
        return obj.nombre_completo
    nombre_completo.short_description = 'Nombre Completo'
    nombre_completo.admin_order_field = 'apellido'


@admin.register(models.Mascota)
class MascotaAdmin(admin.ModelAdmin):
    """Admin para mascotas"""
    list_display = [
        'nombre', 'especie', 'raza', 'edad', 'residencia_link',
        'residente_link', 'vacunas_al_dia', 'created_at'
    ]
    list_filter = ['especie', 'vacunas_al_dia', 'residencia']
    search_fields = ['nombre', 'especie', 'raza', 'residencia__numero_unidad']
    ordering = ['nombre']

    fieldsets = (
        ('Información Básica', {
            'fields': ('nombre', 'especie', 'raza', 'edad', 'descripcion')
        }),
        ('Propietarios', {
            'fields': ('residencia', 'residente')
        }),
        ('Salud', {
            'fields': ('vacunas_al_dia', 'foto')
        }),
        ('Auditoría', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    readonly_fields = ['created_at', 'updated_at']

    def residencia_link(self, obj):
        if obj.residencia:
            url = reverse('admin:accounts_residencia_change', args=[obj.residencia.id])
            return format_html('<a href="{}">{}</a>', url, obj.residencia.numero_unidad)
        return '-'
    residencia_link.short_description = 'Residencia'
    residencia_link.admin_order_field = 'residencia__numero_unidad'

    def residente_link(self, obj):
        if obj.residente:
            url = reverse('admin:accounts_residente_change', args=[obj.residente.id])
            return format_html('<a href="{}">{}</a>', url, obj.residente.nombre_completo)
        return '-'
    residente_link.short_description = 'Residente'
    residente_link.admin_order_field = 'residente__apellido'


@admin.register(models.Bitacora)
class BitacoraAdmin(admin.ModelAdmin):
    """Admin para bitácora de auditoría"""
    list_display = [
        'created_at', 'usuario_link', 'accion_colored', 'modelo',
        'objeto_id', 'exito_icon', 'ip_address', 'duracion_display'
    ]
    list_filter = [
        'accion', 'modelo', 'exito', 'created_at',
        ('usuario', admin.RelatedOnlyFieldListFilter)
    ]
    search_fields = [
        'usuario__username', 'usuario__email', 'descripcion',
        'modelo', 'objeto_id', 'ip_address'
    ]
    ordering = ['-created_at']
    readonly_fields = [
        'created_at', 'updated_at', 'usuario', 'accion', 'modelo',
        'objeto_id', 'descripcion', 'datos_anteriores', 'datos_nuevos',
        'ip_address', 'user_agent', 'url', 'metodo_http', 'exito',
        'duracion_ms', 'session_id'
    ]

    fieldsets = (
        ('Información Básica', {
            'fields': ('usuario', 'accion', 'modelo', 'objeto_id', 'descripcion')
        }),
        ('Datos Técnicos', {
            'fields': ('ip_address', 'user_agent', 'url', 'metodo_http'),
            'classes': ('collapse',)
        }),
        ('Estado y Rendimiento', {
            'fields': ('exito', 'duracion_ms', 'session_id'),
            'classes': ('collapse',)
        }),
        ('Datos del Cambio', {
            'fields': ('datos_anteriores', 'datos_nuevos'),
            'classes': ('collapse',)
        }),
        ('Auditoría', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def usuario_link(self, obj):
        if obj.usuario:
            url = reverse('admin:accounts_usuario_change', args=[obj.usuario.id])
            return format_html('<a href="{}">{}</a>', url, obj.usuario.username)
        return format_html('<span style="color: #999;">Sistema</span>')
    usuario_link.short_description = 'Usuario'
    usuario_link.admin_order_field = 'usuario__username'

    def accion_colored(self, obj):
        colors = {
            'CREATE': '#28a745',      # Verde
            'UPDATE': '#ffc107',      # Amarillo
            'DELETE': '#dc3545',      # Rojo
            'LOGIN': '#17a2b8',       # Azul claro
            'LOGOUT': '#6c757d',      # Gris
            'VIEW': '#007bff',        # Azul
            'ERROR': '#dc3545',       # Rojo
            'ACTIVATE': '#28a745',    # Verde
            'DEACTIVATE': '#dc3545',  # Rojo
        }
        color = colors.get(obj.accion, '#6c757d')
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            color, obj.get_accion_display()
        )
    accion_colored.short_description = 'Acción'

    def exito_icon(self, obj):
        if obj.exito:
            return format_html('<span style="color: #28a745;">✓</span>')
        else:
            return format_html('<span style="color: #dc3545;">✗</span>')
    exito_icon.short_description = 'Éxito'

    def duracion_display(self, obj):
        if obj.duracion_ms:
            if obj.duracion_ms < 1000:
                return f"{obj.duracion_ms}ms"
            else:
                return f"{obj.duracion_ms/1000:.2f}s"
        return '-'
    duracion_display.short_description = 'Duración'

    def has_add_permission(self, request):
        """No permitir crear registros manualmente"""
        return False

    def has_delete_permission(self, request, obj=None):
        """Solo permitir eliminar registros antiguos (más de 90 días)"""
        if obj:
            from django.utils import timezone
            from datetime import timedelta
            return obj.created_at < (timezone.now() - timedelta(days=90))
        return False

    def get_queryset(self, request):
        """Optimizar consultas con select_related"""
        return super().get_queryset(request).select_related('usuario')
