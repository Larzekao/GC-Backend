from rest_framework.routers import DefaultRouter
from django.urls import path, include
from .views import (
	ConceptoPagoViewSet, 
	FacturaViewSet, 
	PagoViewSet, 
	EstadoCuentaViewSet, 
	PresupuestoViewSet, 
	CategoriaPresupuestoViewSet, 
	DetallePresupuestoViewSet
)

router = DefaultRouter()
router.register(r'conceptos-pago', ConceptoPagoViewSet, basename='conceptopago')
router.register(r'facturas', FacturaViewSet, basename='factura')
router.register(r'pagos', PagoViewSet, basename='pago')
router.register(r'estados-cuenta', EstadoCuentaViewSet, basename='estado-cuenta')
router.register(r'presupuestos', PresupuestoViewSet, basename='presupuesto')
router.register(r'categorias-presupuesto', CategoriaPresupuestoViewSet, basename='categoria-presupuesto')
router.register(r'detalles-presupuesto', DetallePresupuestoViewSet, basename='detalle-presupuesto')

urlpatterns = [
    path('', include(router.urls)),
]
