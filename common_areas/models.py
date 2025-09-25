from django.db import models
from django.core.validators import MinValueValidator
from accounts.models import TimestampedModel, Residente


class AreaComun(TimestampedModel):
    """Áreas comunes del condominio"""
    TIPOS = [
        ('salon_eventos', 'Salón de Eventos'),
        ('piscina', 'Piscina'),
        ('gimnasio', 'Gimnasio'),
        ('cancha_deportiva', 'Cancha Deportiva'),
        ('salon_juegos', 'Salón de Juegos'),
        ('terraza', 'Terraza'),
        ('bbq', 'Área de BBQ'),
        ('parque_infantil', 'Parque Infantil'),
        ('sala_reuniones', 'Sala de Reuniones'),
        ('otro', 'Otro'),
    ]
    
    ESTADOS = [
        ('disponible', 'Disponible'),
        ('ocupada', 'Ocupada'),
        ('mantenimiento', 'En Mantenimiento'),
        ('fuera_servicio', 'Fuera de Servicio'),
    ]
    
    nombre = models.CharField(max_length=150)
    tipo = models.CharField(max_length=50, choices=TIPOS, default='otro')
    descripcion = models.TextField(blank=True)
    ubicacion = models.CharField(max_length=200, blank=True)
    capacidad_personas = models.PositiveIntegerField(null=True, blank=True)
    costo_hora = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], default=0)
    costo_deposito = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], default=0)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='disponible')
    requiere_reserva = models.BooleanField(default=True)
    imagen = models.ImageField(upload_to='areas_comunes/', blank=True, null=True)
    
    # Configuración de disponibilidad
    disponible_24h = models.BooleanField(default=False)
    hora_apertura = models.TimeField(null=True, blank=True)
    hora_cierre = models.TimeField(null=True, blank=True)
    
    # Reglas y restricciones
    edad_minima = models.PositiveIntegerField(null=True, blank=True)
    requiere_supervision = models.BooleanField(default=False)
    permite_mascotas = models.BooleanField(default=False)
    permite_musica = models.BooleanField(default=True)
    tiempo_minimo_reserva = models.PositiveIntegerField(default=1, help_text="Horas mínimas de reserva")
    tiempo_maximo_reserva = models.PositiveIntegerField(default=8, help_text="Horas máximas de reserva")

    class Meta:
        verbose_name = 'Área Común'
        verbose_name_plural = 'Áreas Comunes'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

    def esta_disponible(self, fecha, hora_inicio, hora_fin):
        """Verifica si el área está disponible en un horario específico"""
        if self.estado != 'disponible':
            return False
        
        # Verificar conflictos con otras reservas
        conflictos = self.reservas.filter(
            fecha=fecha,
            estado__in=['confirmada', 'pendiente'],
            hora_inicio__lt=hora_fin,
            hora_fin__gt=hora_inicio
        ).exists()
        
        return not conflictos


class Horario(TimestampedModel):
    """Horarios de funcionamiento de áreas comunes"""
    DIAS_SEMANA = [
        ('lunes', 'Lunes'),
        ('martes', 'Martes'),
        ('miercoles', 'Miércoles'),
        ('jueves', 'Jueves'),
        ('viernes', 'Viernes'),
        ('sabado', 'Sábado'),
        ('domingo', 'Domingo'),
    ]
    
    area = models.ForeignKey(AreaComun, on_delete=models.CASCADE, related_name='horarios')
    dia_semana = models.CharField(max_length=20, choices=DIAS_SEMANA)
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    activo = models.BooleanField(default=True)

    class Meta:
        unique_together = ('area', 'dia_semana', 'hora_inicio', 'hora_fin')
        verbose_name = 'Horario'
        verbose_name_plural = 'Horarios'
        ordering = ['dia_semana', 'hora_inicio']

    def __str__(self):
        return f"{self.area.nombre} - {self.get_dia_semana_display()}: {self.hora_inicio}-{self.hora_fin}"


class Regla(TimestampedModel):
    """Reglas específicas por área común"""
    TIPOS = [
        ('general', 'General'),
        ('uso', 'Uso del Área'),
        ('comportamiento', 'Comportamiento'),
        ('limpieza', 'Limpieza'),
        ('seguridad', 'Seguridad'),
        ('restriccion', 'Restricción'),
    ]
    
    area = models.ForeignKey(AreaComun, on_delete=models.SET_NULL, null=True, blank=True, related_name='reglas')
    tipo = models.CharField(max_length=20, choices=TIPOS, default='general')
    titulo = models.CharField(max_length=150)
    descripcion = models.TextField()
    obligatoria = models.BooleanField(default=True)
    activa = models.BooleanField(default=True)
    orden = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = 'Regla'
        verbose_name_plural = 'Reglas'
        ordering = ['area', 'orden', 'titulo']

    def __str__(self):
        area_nombre = self.area.nombre if self.area else "General"
        return f"{area_nombre} - {self.titulo}"


class Reserva(TimestampedModel):
    """Reservas de áreas comunes"""
    ESTADOS = [
        ('pendiente', 'Pendiente'),
        ('confirmada', 'Confirmada'),
        ('en_uso', 'En Uso'),
        ('completada', 'Completada'),
        ('cancelada', 'Cancelada'),
        ('no_show', 'No Show'),
    ]
    
    TIPOS_EVENTO = [
        ('familiar', 'Reunión Familiar'),
        ('cumpleanos', 'Cumpleaños'),
        ('reunion', 'Reunión'),
        ('ejercicio', 'Ejercicio'),
        ('recreacion', 'Recreación'),
        ('otro', 'Otro'),
    ]
    
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='reservas')
    area = models.ForeignKey(AreaComun, on_delete=models.CASCADE, related_name='reservas')
    fecha = models.DateField()
    hora_inicio = models.TimeField()
    hora_fin = models.TimeField()
    tipo_evento = models.CharField(max_length=20, choices=TIPOS_EVENTO, default='otro')
    descripcion = models.TextField(blank=True)
    numero_invitados = models.PositiveIntegerField(default=1)
    
    # Costos
    costo_reserva = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], default=0)
    costo_deposito = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], default=0)
    costo_total = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)], default=0)
    
    # Estado y pagos
    estado = models.CharField(max_length=20, choices=ESTADOS, default='pendiente')
    referencia_pago = models.CharField(max_length=150, blank=True)
    pagado = models.BooleanField(default=False)
    deposito_devuelto = models.BooleanField(default=False)
    
    # Información adicional
    telefono_contacto = models.CharField(max_length=30, blank=True)
    observaciones = models.TextField(blank=True)
    requiere_setup_especial = models.BooleanField(default=False)
    setup_especial = models.TextField(blank=True)
    
    # Control de uso
    hora_inicio_real = models.TimeField(null=True, blank=True)
    hora_fin_real = models.TimeField(null=True, blank=True)
    calificacion = models.PositiveIntegerField(null=True, blank=True, choices=[(i, i) for i in range(1, 6)])
    comentarios_finales = models.TextField(blank=True)

    class Meta:
        ordering = ['-fecha', '-hora_inicio']
        unique_together = ('area', 'fecha', 'hora_inicio', 'hora_fin')
        verbose_name = 'Reserva'
        verbose_name_plural = 'Reservas'

    def __str__(self):
        return f"{self.area.nombre} - {self.fecha} ({self.residente.nombre_completo})"

    def save(self, *args, **kwargs):
        # Calcular costo total automáticamente
        self.costo_total = self.costo_reserva + self.costo_deposito
        super().save(*args, **kwargs)

    def duracion_horas(self):
        """Calcula la duración en horas de la reserva"""
        from datetime import datetime, timedelta
        inicio = datetime.combine(datetime.today(), self.hora_inicio)
        fin = datetime.combine(datetime.today(), self.hora_fin)
        if fin < inicio:  # Cruza medianoche
            fin += timedelta(days=1)
        return (fin - inicio).seconds // 3600

    @property
    def puede_cancelar(self):
        """Determina si la reserva puede ser cancelada"""
        from datetime import date, datetime, timedelta
        now = datetime.now()
        fecha_hora_reserva = datetime.combine(self.fecha, self.hora_inicio)
        
        # Puede cancelar si faltan más de 24 horas y está pendiente o confirmada
        return (fecha_hora_reserva - now > timedelta(hours=24) and 
                self.estado in ['pendiente', 'confirmada'])


class MantenimientoArea(TimestampedModel):
    """Registros de mantenimiento de áreas comunes"""
    TIPOS = [
        ('preventivo', 'Preventivo'),
        ('correctivo', 'Correctivo'),
        ('limpieza', 'Limpieza'),
        ('reparacion', 'Reparación'),
        ('inspeccion', 'Inspección'),
    ]
    
    ESTADOS = [
        ('programado', 'Programado'),
        ('en_proceso', 'En Proceso'),
        ('completado', 'Completado'),
        ('cancelado', 'Cancelado'),
    ]
    
    area = models.ForeignKey(AreaComun, on_delete=models.CASCADE, related_name='mantenimientos')
    tipo = models.CharField(max_length=20, choices=TIPOS)
    titulo = models.CharField(max_length=150)
    descripcion = models.TextField()
    fecha_programada = models.DateTimeField()
    fecha_completada = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='programado')
    costo = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    realizado_por = models.CharField(max_length=150, blank=True)
    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Mantenimiento de Área'
        verbose_name_plural = 'Mantenimientos de Áreas'
        ordering = ['-fecha_programada']

    def __str__(self):
        return f"{self.area.nombre} - {self.titulo} ({self.fecha_programada.strftime('%d/%m/%Y')})"
