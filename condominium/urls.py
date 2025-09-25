from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)
from accounts.serializers_auth import CustomTokenObtainPairSerializer

# Custom token view
class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
    
    # JWT Authentication
    path('api/auth/token/', CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/auth/token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    
    # API de la aplicación accounts
    path('api/accounts/', include('accounts.urls')),
    # Las URLs de las API están ahora en aplicaciones especializadas
    # path('api/security/', include('security.urls')),
    # path('api/common-areas/', include('common_areas.urls')),
    # path('api/finance/', include('finance.urls')),
    # path('api/maintenance/', include('maintenance.urls')),
    # path('api/communication/', include('communication.urls')),
    # path('api/analytics/', include('analytics.urls')),
]