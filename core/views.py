from rest_framework import viewsets, permissions

# Las vistas se han movido a aplicaciones especializadas
# Las vistas están ahora en cada aplicación correspondiente:
# - accounts/views.py: UsuarioViewSet, RolViewSet, ResidenciaViewSet, etc.
# - security/views.py: VehiculoViewSet, VisitanteViewSet, etc.
# - common_areas/views.py: AreaComunViewSet, ReservaViewSet, etc.
# - finance/views.py: ConceptoPagoViewSet, FacturaViewSet, etc.
# - maintenance/views.py: PersonalViewSet, TareaViewSet, etc.
# - communication/views.py: ComunicadoViewSet, NotificacionViewSet, etc.
# - analytics/views.py: ReporteViewSet, PrediccionViewSet, etc.

class IsAdminOrReadOnly(permissions.BasePermission):
    """Allow read for any, write for admin users."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user and request.user.is_staff