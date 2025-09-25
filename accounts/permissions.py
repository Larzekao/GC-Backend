from rest_framework.permissions import BasePermission, SAFE_METHODS
from typing import List, Optional


class SmartCondominiumBasePermission(BasePermission):
    """Clase base con helpers comunes para el sistema Smart Condominium."""
    
    def _has_group(self, user, group_names: List[str]) -> bool:
        """Verifica si el usuario pertenece a alguno de los grupos especificados."""
        if not user.is_authenticated:
            return False
        return user.groups.filter(name__in=group_names).exists()
    
    def _is_owner(self, user, obj, owner_attrs: List[str] = None) -> bool:
        """Verifica si el usuario es propietario del objeto usando múltiples atributos posibles."""
        if not owner_attrs:
            owner_attrs = ['usuario', 'residente', 'personal', 'autor', 'responsable', 'solicitante']
        
        for attr in owner_attrs:
            owner = getattr(obj, attr, None)
            if owner == user:
                return True
            # Para modelos que tienen residente.usuario
            if hasattr(owner, 'usuario') and owner.usuario == user:
                return True
        return False
    
    def _bypass_for_staff(self, user) -> bool:
        """Bypass para staff y superusers."""
        return user.is_superuser or user.is_staff


class IsAdmin(SmartCondominiumBasePermission):
    """
    Administrador del condominio: acceso completo a todas las funcionalidades.
    Puede gestionar usuarios, residencias, configuraciones globales.
    """

    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, ["ADMIN"])


class IsResidente(SmartCondominiumBasePermission):
    """
    Residente propietario: puede gestionar sus propias reservas, pagos, 
    solicitudes de mantenimiento y comunicaciones.
    """

    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, ["RESIDENTE"])
    
    def has_object_permission(self, request, view, obj):
        if self._bypass_for_staff(request.user):
            return True
        if request.method in SAFE_METHODS:
            return True
        return self._is_owner(request.user, obj, ['usuario', 'residente'])


class IsInquilino(SmartCondominiumBasePermission):
    """
    Inquilino: permisos similares a residente pero con algunas restricciones.
    No puede modificar datos de la residencia ni gestionar otros residentes.
    """

    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, ["INQUILINO"])
    
    def has_object_permission(self, request, view, obj):
        if self._bypass_for_staff(request.user):
            return True
        if request.method in SAFE_METHODS:
            return True
        return self._is_owner(request.user, obj, ['usuario', 'residente'])


class IsSeguridad(SmartCondominiumBasePermission):
    """
    Personal de seguridad: gestiona visitantes, vehículos, cámaras,
    eventos de seguridad, registros de acceso y alertas de IA.
    """
    
    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, ["SEGURIDAD"])
    
    def has_object_permission(self, request, view, obj):
        if self._bypass_for_staff(request.user):
            return True
        if request.method in SAFE_METHODS:
            return True
        # Personal de seguridad puede modificar registros que creó
        return self._is_owner(request.user, obj, ['usuario', 'personal', 'responsable'])


class IsMantenimiento(SmartCondominiumBasePermission):
    """
    Personal de mantenimiento: gestiona tareas, inventario, materiales,
    solicitudes de mantenimiento y programación de trabajos.
    """
    
    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, ["MANTENIMIENTO"])
    
    def has_object_permission(self, request, view, obj):
        if self._bypass_for_staff(request.user):
            return True
        if request.method in SAFE_METHODS:
            return True
        return self._is_owner(request.user, obj, ['responsable', 'personal', 'asignado_a'])


class IsFinance(SmartCondominiumBasePermission):
    """
    Personal de finanzas/contabilidad: gestiona facturación, pagos,
    presupuestos, estados de cuenta y reportes financieros.
    """
    
    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, ["FINANZAS", "CONTABILIDAD"])
    
    def has_object_permission(self, request, view, obj):
        if self._bypass_for_staff(request.user):
            return True
        if request.method in SAFE_METHODS:
            return True
        return self._is_owner(request.user, obj, ['usuario', 'responsable', 'creado_por'])


class IsCommunication(SmartCondominiumBasePermission):
    """
    Gestor de comunicaciones: maneja comunicados, eventos, encuestas,
    notificaciones y sistema de mensajería interna.
    """
    
    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, ["COMUNICACION", "ADMIN"])
    
    def has_object_permission(self, request, view, obj):
        if self._bypass_for_staff(request.user):
            return True
        if request.method in SAFE_METHODS:
            return True
        return self._is_owner(request.user, obj, ['autor', 'usuario', 'creado_por'])


class IsAnalytics(SmartCondominiumBasePermission):
    """
    Analista de datos: acceso a reportes, métricas, predicciones IA,
    dashboards y análisis de comportamiento.
    """
    
    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, ["ANALYTICS", "ADMIN"])
    
    def has_object_permission(self, request, view, obj):
        if self._bypass_for_staff(request.user):
            return True
        # Analytics generalmente es solo lectura para la mayoría
        return request.method in SAFE_METHODS


# Permisos combinados para casos de uso complejos
class IsResidenteOrInquilino(SmartCondominiumBasePermission):
    """Permite acceso tanto a residentes como inquilinos."""
    
    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, ["RESIDENTE", "INQUILINO"])
    
    def has_object_permission(self, request, view, obj):
        if self._bypass_for_staff(request.user):
            return True
        if request.method in SAFE_METHODS:
            return True
        return self._is_owner(request.user, obj, ['usuario', 'residente'])


class IsStaffOrAdmin(SmartCondominiumBasePermission):
    """Permite acceso a personal de cualquier tipo o administradores."""
    
    def has_permission(self, request, view):
        if self._bypass_for_staff(request.user):
            return True
        return self._has_group(request.user, [
            "ADMIN", "SEGURIDAD", "MANTENIMIENTO", 
            "FINANZAS", "COMUNICACION", "ANALYTICS"
        ])


class IsOwnerOrReadOnly(SmartCondominiumBasePermission):
    """
    Permite lectura a todos los autenticados, escritura solo al propietario.
    Útil para objetos que pueden ser vistos por todos pero modificados solo por el dueño.
    """
    
    def has_permission(self, request, view):
        return request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        if self._bypass_for_staff(request.user):
            return True
        if request.method in SAFE_METHODS:
            return True
        return self._is_owner(request.user, obj)