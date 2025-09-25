from django.db import models
from accounts.models import TimestampedModel, Residente


class Personal(TimestampedModel):
    """Personal del condominio"""
    TIPOS = [
        ('administrador', 'Administrador'),
        ('conserje', 'Conserje'),
        ('seguridad', 'Seguridad'),
        ('limpieza', 'Limpieza'),
        ('mantenimiento', 'Mantenimiento'),
        ('jardineria', 'Jardinería'),
        ('contador', 'Contador'),
        ('externo', 'Contratista Externo'),
    ]
    
    TURNOS = [
        ('mañana', 'Mañana (6:00-14:00)'),
        ('tarde', 'Tarde (14:00-22:00)'),
        ('noche', 'Noche (22:00-6:00)'),
        ('completo', 'Tiempo Completo'),
        ('medio_tiempo', 'Medio Tiempo'),
    ]
    
    nombre = models.CharField(max_length=150)
    apellido = models.CharField(max_length=150)
    cedula = models.CharField(max_length=20, unique=True)
    telefono = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    direccion = models.TextField(blank=True)
    
    # Información laboral
    cargo = models.CharField(max_length=100)
    tipo = models.CharField(max_length=20, choices=TIPOS)
    fecha_ingreso = models.DateField()
    fecha_salida = models.DateField(null=True, blank=True)
    turno = models.CharField(max_length=20, choices=TURNOS, default='completo')
    salario = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    activo = models.BooleanField(default=True)
    
    # Información adicional
    foto = models.ImageField(upload_to='personal/', blank=True, null=True)
    descripcion = models.TextField(blank=True)
    habilidades = models.TextField(blank=True, help_text="Habilidades y certificaciones")
    
    # Contacto de emergencia
    contacto_emergencia = models.CharField(max_length=150, blank=True)
    telefono_emergencia = models.CharField(max_length=30, blank=True)

    class Meta:
        verbose_name = 'Personal'
        verbose_name_plural = 'Personal'
        ordering = ['apellido', 'nombre']

    def __str__(self):
        return f"{self.nombre} {self.apellido} - {self.cargo}"

    @property
    def nombre_completo(self):
        return f"{self.nombre} {self.apellido}"

    @property
    def años_servicio(self):
        from datetime import date
        fecha_fin = self.fecha_salida or date.today()
        return (fecha_fin - self.fecha_ingreso).days // 365


class Tarea(TimestampedModel):
    """Tareas de mantenimiento"""
    TIPOS = [
        ('mantenimiento', 'Mantenimiento'),
        ('limpieza', 'Limpieza'),
        ('reparacion', 'Reparación'),
        ('inspeccion', 'Inspección'),
        ('jardineria', 'Jardinería'),
        ('seguridad', 'Seguridad'),
        ('administracion', 'Administración'),
        ('otro', 'Otro'),
    ]
    
    PRIORIDADES = [
        ('baja', 'Baja'),
        ('media', 'Media'),
        ('alta', 'Alta'),
        ('urgente', 'Urgente'),
        ('critica', 'Crítica'),
    ]
    
    ESTADOS = [
        ('pendiente', 'Pendiente'),
        ('asignada', 'Asignada'),
        ('en_progreso', 'En Progreso'),
        ('pausada', 'Pausada'),
        ('completada', 'Completada'),
        ('cancelada', 'Cancelada'),
    ]
    
    FRECUENCIAS = [
        ('unica', 'Única vez'),
        ('diaria', 'Diaria'),
        ('semanal', 'Semanal'),
        ('mensual', 'Mensual'),
        ('trimestral', 'Trimestral'),
        ('semestral', 'Semestral'),
        ('anual', 'Anual'),
    ]
    
    # Información básica
    titulo = models.CharField(max_length=200)
    descripcion = models.TextField()
    tipo = models.CharField(max_length=20, choices=TIPOS)
    prioridad = models.CharField(max_length=10, choices=PRIORIDADES, default='media')
    estado = models.CharField(max_length=20, choices=ESTADOS, default='pendiente')
    
    # Asignación
    personal_asignado = models.ForeignKey(Personal, on_delete=models.SET_NULL, null=True, blank=True, related_name='tareas')
    creada_por = models.CharField(max_length=150, blank=True)
    
    # Fechas
    fecha_programada = models.DateField(blank=True, null=True)
    fecha_limite = models.DateField(blank=True, null=True)
    fecha_inicio = models.DateTimeField(blank=True, null=True)
    fecha_completada = models.DateTimeField(blank=True, null=True)
    
    # Recurencia
    es_recurrente = models.BooleanField(default=False)
    frecuencia = models.CharField(max_length=20, choices=FRECUENCIAS, default='unica')
    proxima_ejecucion = models.DateField(null=True, blank=True)
    
    # Ubicación
    ubicacion = models.CharField(max_length=200, blank=True)
    area_afectada = models.CharField(max_length=100, blank=True)
    
    # Costos y recursos
    costo_estimado = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    costo_real = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    materiales_necesarios = models.TextField(blank=True)
    
    # Seguimiento
    tiempo_estimado_horas = models.PositiveIntegerField(null=True, blank=True)
    tiempo_real_horas = models.PositiveIntegerField(null=True, blank=True)
    observaciones = models.TextField(blank=True)
    evidencia_foto = models.ImageField(upload_to='tareas/', blank=True, null=True)
    
    # Solicitud de residente
    solicitada_por_residente = models.ForeignKey(Residente, on_delete=models.SET_NULL, null=True, blank=True, related_name='tareas_solicitadas')

    class Meta:
        verbose_name = 'Tarea'
        verbose_name_plural = 'Tareas'
        ordering = ['-fecha_programada', '-prioridad']

    def __str__(self):
        return f"{self.titulo} - {self.get_estado_display()}"

    def save(self, *args, **kwargs):
        # Si es recurrente, calcular próxima ejecución
        if self.es_recurrente and self.estado == 'completada' and self.fecha_completada:
            from datetime import timedelta
            if self.frecuencia == 'diaria':
                self.proxima_ejecucion = self.fecha_completada.date() + timedelta(days=1)
            elif self.frecuencia == 'semanal':
                self.proxima_ejecucion = self.fecha_completada.date() + timedelta(weeks=1)
            elif self.frecuencia == 'mensual':
                self.proxima_ejecucion = self.fecha_completada.date() + timedelta(days=30)
            elif self.frecuencia == 'trimestral':
                self.proxima_ejecucion = self.fecha_completada.date() + timedelta(days=90)
            elif self.frecuencia == 'semestral':
                self.proxima_ejecucion = self.fecha_completada.date() + timedelta(days=180)
            elif self.frecuencia == 'anual':
                self.proxima_ejecucion = self.fecha_completada.date() + timedelta(days=365)
        
        super().save(*args, **kwargs)

    @property
    def esta_vencida(self):
        from datetime import date
        return (self.fecha_limite and self.fecha_limite < date.today() and 
                self.estado not in ['completada', 'cancelada'])

    @property
    def duracion_real(self):
        if self.fecha_inicio and self.fecha_completada:
            return self.fecha_completada - self.fecha_inicio
        return None


class InventarioMaterial(TimestampedModel):
    """Inventario de materiales y herramientas"""
    CATEGORIAS = [
        ('herramientas', 'Herramientas'),
        ('materiales', 'Materiales'),
        ('quimicos', 'Químicos'),
        ('electricidad', 'Electricidad'),
        ('plomeria', 'Plomería'),
        ('pintura', 'Pintura'),
        ('jardineria', 'Jardinería'),
        ('limpieza', 'Limpieza'),
        ('seguridad', 'Seguridad'),
        ('oficina', 'Oficina'),
    ]
    
    UNIDADES = [
        ('unidad', 'Unidad'),
        ('metro', 'Metro'),
        ('litro', 'Litro'),
        ('kilo', 'Kilogramo'),
        ('caja', 'Caja'),
        ('rollo', 'Rollo'),
        ('galón', 'Galón'),
    ]
    
    nombre = models.CharField(max_length=150)
    codigo = models.CharField(max_length=50, unique=True, blank=True)
    categoria = models.CharField(max_length=20, choices=CATEGORIAS)
    descripcion = models.TextField(blank=True)
    
    # Inventario
    cantidad_stock = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    cantidad_minima = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    unidad = models.CharField(max_length=20, choices=UNIDADES, default='unidad')
    
    # Costos
    costo_unitario = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    proveedor = models.CharField(max_length=150, blank=True)
    
    # Estado
    activo = models.BooleanField(default=True)
    ubicacion_almacen = models.CharField(max_length=100, blank=True)

    class Meta:
        verbose_name = 'Material de Inventario'
        verbose_name_plural = 'Inventario de Materiales'
        ordering = ['categoria', 'nombre']

    def __str__(self):
        return f"{self.nombre} ({self.cantidad_stock} {self.unidad})"

    @property
    def necesita_reposicion(self):
        return self.cantidad_stock <= self.cantidad_minima

    @property
    def valor_total_stock(self):
        if self.costo_unitario:
            return self.cantidad_stock * self.costo_unitario
        return 0


class MovimientoInventario(TimestampedModel):
    """Movimientos de inventario"""
    TIPOS = [
        ('entrada', 'Entrada'),
        ('salida', 'Salida'),
        ('ajuste', 'Ajuste'),
        ('transferencia', 'Transferencia'),
    ]
    
    material = models.ForeignKey(InventarioMaterial, on_delete=models.CASCADE, related_name='movimientos')
    tipo = models.CharField(max_length=20, choices=TIPOS)
    cantidad = models.DecimalField(max_digits=10, decimal_places=2)
    motivo = models.CharField(max_length=200)
    responsable = models.ForeignKey(Personal, on_delete=models.SET_NULL, null=True, blank=True)
    tarea_relacionada = models.ForeignKey(Tarea, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Información adicional
    proveedor = models.CharField(max_length=150, blank=True)
    numero_factura = models.CharField(max_length=50, blank=True)
    costo_unitario = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Movimiento de Inventario'
        verbose_name_plural = 'Movimientos de Inventario'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.material.nombre} ({self.cantidad})"

    def save(self, *args, **kwargs):
        # Actualizar stock del material
        if self.tipo == 'entrada':
            self.material.cantidad_stock += self.cantidad
        elif self.tipo == 'salida':
            self.material.cantidad_stock -= self.cantidad
        elif self.tipo == 'ajuste':
            # Para ajustes, la cantidad es el nuevo total
            self.material.cantidad_stock = self.cantidad
        
        self.material.save()
        super().save(*args, **kwargs)


class SolicitudMantenimiento(TimestampedModel):
    """Solicitudes de mantenimiento de residentes"""
    TIPOS = [
        ('plomeria', 'Plomería'),
        ('electricidad', 'Electricidad'),
        ('aire_acondicionado', 'Aire Acondicionado'),
        ('pintura', 'Pintura'),
        ('carpinteria', 'Carpintería'),
        ('cerrajeria', 'Cerrajería'),
        ('jardineria', 'Jardinería'),
        ('limpieza', 'Limpieza'),
        ('otro', 'Otro'),
    ]
    
    ESTADOS = [
        ('recibida', 'Recibida'),
        ('evaluando', 'Evaluando'),
        ('aprobada', 'Aprobada'),
        ('en_proceso', 'En Proceso'),
        ('completada', 'Completada'),
        ('rechazada', 'Rechazada'),
    ]
    
    URGENCIAS = [
        ('baja', 'Baja'),
        ('media', 'Media'),
        ('alta', 'Alta'),
        ('emergencia', 'Emergencia'),
    ]
    
    # Información básica
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='solicitudes_mantenimiento')
    titulo = models.CharField(max_length=200)
    descripcion = models.TextField()
    tipo = models.CharField(max_length=30, choices=TIPOS)
    urgencia = models.CharField(max_length=20, choices=URGENCIAS, default='media')
    
    # Estado y seguimiento
    estado = models.CharField(max_length=20, choices=ESTADOS, default='recibida')
    tarea_generada = models.OneToOneField(Tarea, on_delete=models.SET_NULL, null=True, blank=True, related_name='solicitud_origen')
    
    # Información adicional
    ubicacion = models.CharField(max_length=200, blank=True)
    foto_problema = models.ImageField(upload_to='solicitudes/', blank=True, null=True)
    costo_estimado = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    requiere_aprobacion = models.BooleanField(default=False)
    
    # Fechas
    fecha_solicitud = models.DateTimeField(auto_now_add=True)
    fecha_respuesta = models.DateTimeField(null=True, blank=True)
    fecha_completada = models.DateTimeField(null=True, blank=True)
    
    # Respuesta del administrador
    respuesta_admin = models.TextField(blank=True)
    respondida_por = models.CharField(max_length=150, blank=True)

    class Meta:
        verbose_name = 'Solicitud de Mantenimiento'
        verbose_name_plural = 'Solicitudes de Mantenimiento'
        ordering = ['-fecha_solicitud']

    def __str__(self):
        return f"{self.titulo} - {self.residente.nombre_completo} ({self.get_estado_display()})"
