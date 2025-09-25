from django.db import models

# Los modelos se han movido a aplicaciones especializadas:
# - Usuario, Rol, Residente, Residencia, Mascota -> accounts
# - Vehiculo, Visitante -> security  
# - AreaComun, Horario, Regla, Reserva -> common_areas
# - ConceptoPago, Factura, DetalleFactura -> finance
# - Personal, Tarea -> maintenance

# Esta aplicación se mantiene para compatibilidad durante la migración
# y puede ser eliminada una vez completada la migración de datos
