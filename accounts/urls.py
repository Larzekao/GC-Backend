from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views
from .views import CustomTokenObtainPairView, logout, logout_all
from rest_framework_simplejwt.views import TokenRefreshView

# Crear el router y registrar los ViewSets
router = DefaultRouter()
router.register(r'roles', views.RolViewSet)
router.register(r'usuarios', views.UsuarioViewSet)
router.register(r'residencias', views.ResidenciaViewSet)
router.register(r'residentes', views.ResidenteViewSet)
router.register(r'vehiculos', views.VehiculoViewSet)
router.register(r'mascotas', views.MascotaViewSet)
router.register(r'bitacora', views.BitacoraViewSet)
router.register(r'permisos', views.PermisoViewSet)

# URLs de la aplicación
urlpatterns = [
    # Incluir todas las rutas del router
    path('', include(router.urls)),
    
    # URLs para perfil de usuario
    path('profile/', views.UsuarioViewSet.as_view({'get': 'me', 'put': 'profile'}), name='user_profile'),
    path('change-my-password/', views.UsuarioViewSet.as_view({'post': 'change_my_password'}), name='change_my_password'),

    # URLs para residentes completos (tabla + usuarios con rol)
    path('residentes-completos/', views.residentes_completos, name='residentes_completos'),

    # URLs para recuperación de contraseña
    path('password-reset/', views.password_reset_request, name='password_reset_request'),
    path('password-reset-confirm/', views.password_reset_confirm, name='password_reset_confirm'),
    # JWT authentication endpoints
    path('token/', CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('token/logout/', logout, name='token_logout'),
    path('token/logout-all/', logout_all, name='token_logout_all'),
]