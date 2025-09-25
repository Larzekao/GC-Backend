from django.contrib import admin

# Los modelos se han movido a aplicaciones especializadas
# Los registros de admin están ahora en cada aplicación correspondiente:
# - accounts/admin.py: Usuario, Rol, Residencia, Residente, Mascota
# - security/admin.py: Vehiculo, Visitante, Camara, EventoSeguridad, RegistroAcceso
# - common_areas/admin.py: AreaComun, Horario, Regla, Reserva, MantenimientoArea
# - finance/admin.py: ConceptoPago, Factura, DetalleFactura, Pago, Presupuesto, EstadoCuenta
# - maintenance/admin.py: Personal, Tarea, InventarioMaterial, SolicitudMantenimiento
# - communication/admin.py: Comunicado, NotificacionPush, ChatMessage, EncuestaResidentes, EventoCalendario
# - analytics/admin.py: ReporteGenerado, PrediccionIA, MetricaRendimiento, AlertaAutomatica, AnalisisComportamiento