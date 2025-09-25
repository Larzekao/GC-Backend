from rest_framework import serializers

# Los serializadores se han movido a aplicaciones especializadas
# Los serializadores están ahora en cada aplicación correspondiente:
# - accounts/serializers.py: UsuarioSerializer, RolSerializer, ResidenciaSerializer, etc.
# - security/serializers.py: VehiculoSerializer, VisitanteSerializer, etc.
# - common_areas/serializers.py: AreaComunSerializer, ReservaSerializer, etc.
# - finance/serializers.py: ConceptoPagoSerializer, FacturaSerializer, etc.
# - maintenance/serializers.py: PersonalSerializer, TareaSerializer, etc.
# - communication/serializers.py: ComunicadoSerializer, NotificacionSerializer, etc.
# - analytics/serializers.py: ReporteSerializer, PrediccionSerializer, etc.