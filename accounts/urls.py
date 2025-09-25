from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views

# Crear el router y registrar los ViewSets
router = DefaultRouter()
router.register(r'roles', views.RolViewSet)
router.register(r'usuarios', views.UsuarioViewSet)
router.register(r'residencias', views.ResidenciaViewSet)
router.register(r'residentes', views.ResidenteViewSet)
router.register(r'vehiculos', views.VehiculoViewSet)
router.register(r'mascotas', views.MascotaViewSet)
router.register(r'bitacora', views.BitacoraViewSet)

# URLs de la aplicación
urlpatterns = [
    # Incluir todas las rutas del router
    path('', include(router.urls)),

    # URLs para recuperación de contraseña
    path('password-reset/', views.password_reset_request, name='password_reset_request'),
    path('password-reset-confirm/', views.password_reset_confirm, name='password_reset_confirm'),
]