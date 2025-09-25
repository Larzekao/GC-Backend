from django.urls import path, include

# Las URLs se han movido a aplicaciones especializadas
# Cada aplicación tiene su propio archivo urls.py con sus endpoints correspondientes
urlpatterns = [
    # Los endpoints están ahora en:
    # - accounts/urls.py: /api/accounts/
    # - security/urls.py: /api/security/
    # - common_areas/urls.py: /api/common-areas/
    # - finance/urls.py: /api/finance/
    # - maintenance/urls.py: /api/maintenance/
    # - communication/urls.py: /api/communication/
    # - analytics/urls.py: /api/analytics/
]