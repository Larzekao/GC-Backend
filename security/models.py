from django.db import models
from accounts.models import TimestampedModel, Residente


class Vehiculo(TimestampedModel):
    """Vehículos de los residentes"""
    TIPOS = [
        ('auto', 'Automóvil'),
        ('moto', 'Motocicleta'),
        ('bicicleta', 'Bicicleta'),
        ('camioneta', 'Camioneta'),
        ('otro', 'Otro'),
    ]
    
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='vehiculos')
    placa = models.CharField(max_length=20, unique=True)
    modelo = models.CharField(max_length=100)
    marca = models.CharField(max_length=50, blank=True)
    año = models.PositiveIntegerField(null=True, blank=True)
    color = models.CharField(max_length=50, blank=True)
    tipo = models.CharField(max_length=20, choices=TIPOS, default='auto')
    activo = models.BooleanField(default=True)
    foto = models.ImageField(upload_to='vehiculos/', blank=True, null=True)

    class Meta:
        verbose_name = 'Vehículo'
        verbose_name_plural = 'Vehículos'
        ordering = ['placa']

    def __str__(self):
        return f"{self.placa} - {self.marca} {self.modelo}"


class Visitante(TimestampedModel):
    """Control de visitantes"""
    ESTADOS = [
        ('esperando', 'Esperando'),
        ('autorizado', 'Autorizado'),
        ('ingresado', 'Ingresado'),
        ('salido', 'Salido'),
        ('rechazado', 'Rechazado'),
    ]
    
    residente = models.ForeignKey(Residente, on_delete=models.SET_NULL, null=True, related_name='visitantes')
    nombre = models.CharField(max_length=150)
    apellido = models.CharField(max_length=150, blank=True)
    cedula = models.CharField(max_length=20, blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    motivo = models.CharField(max_length=255, blank=True)
    fecha_visita = models.DateField()
    hora_entrada = models.TimeField()
    hora_salida = models.TimeField(null=True, blank=True)
    foto = models.ImageField(upload_to='visitantes/', blank=True, null=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='esperando')
    observaciones = models.TextField(blank=True)
    autorizado_por = models.CharField(max_length=150, blank=True)  # Personal de seguridad
    
    # Para IA y reconocimiento facial
    face_encoding = models.JSONField(null=True, blank=True)  # Encoding facial para IA
    reconocimiento_exitoso = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Visitante'
        verbose_name_plural = 'Visitantes'
        ordering = ['-fecha_visita', '-hora_entrada']

    def __str__(self):
        return f"{self.nombre} {self.apellido} ({self.fecha_visita})"

    @property
    def nombre_completo(self):
        return f"{self.nombre} {self.apellido}".strip()


class Camara(TimestampedModel):
    """Cámaras de seguridad del condominio"""
    UBICACIONES = [
        ('entrada_principal', 'Entrada Principal'),
        ('entrada_vehicular', 'Entrada Vehicular'),
        ('area_comun', 'Área Común'),
        ('pasillo', 'Pasillo'),
        ('estacionamiento', 'Estacionamiento'),
        ('ascensor', 'Ascensor'),
        ('otro', 'Otro'),
    ]
    
    nombre = models.CharField(max_length=100)
    ubicacion = models.CharField(max_length=50, choices=UBICACIONES)
    descripcion = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    puerto = models.PositiveIntegerField(default=80)
    activa = models.BooleanField(default=True)
    tiene_ia = models.BooleanField(default=False)  # Si tiene capacidades de IA
    detecta_movimiento = models.BooleanField(default=False)
    reconoce_faces = models.BooleanField(default=False)
    lee_placas = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Cámara'
        verbose_name_plural = 'Cámaras'
        ordering = ['ubicacion', 'nombre']

    def __str__(self):
        return f"{self.nombre} - {self.get_ubicacion_display()}"


class EventoSeguridad(TimestampedModel):
    """Eventos de seguridad detectados por IA"""
    TIPOS = [
        ('acceso_no_autorizado', 'Acceso No Autorizado'),
        ('persona_desconocida', 'Persona Desconocida'),
        ('vehiculo_no_registrado', 'Vehículo No Registrado'),
        ('comportamiento_sospechoso', 'Comportamiento Sospechoso'),
        ('objeto_abandonado', 'Objeto Abandonado'),
        ('multitud', 'Aglomeración'),
        ('otro', 'Otro'),
    ]
    
    CRITICIDAD = [
        ('baja', 'Baja'),
        ('media', 'Media'),
        ('alta', 'Alta'),
        ('crítica', 'Crítica'),
    ]
    
    camara = models.ForeignKey(Camara, on_delete=models.CASCADE, related_name='eventos')
    tipo = models.CharField(max_length=50, choices=TIPOS)
    criticidad = models.CharField(max_length=20, choices=CRITICIDAD, default='media')
    descripcion = models.TextField()
    fecha_hora = models.DateTimeField(auto_now_add=True)
    imagen = models.ImageField(upload_to='eventos/', blank=True, null=True)
    video_url = models.URLField(blank=True, null=True)
    confianza_ia = models.FloatField(null=True, blank=True)  # Nivel de confianza de la IA
    atendido = models.BooleanField(default=False)
    atendido_por = models.CharField(max_length=150, blank=True)
    notas_atencion = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Evento de Seguridad'
        verbose_name_plural = 'Eventos de Seguridad'
        ordering = ['-fecha_hora']

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.fecha_hora.strftime('%d/%m/%Y %H:%M')}"


class RegistroAcceso(TimestampedModel):
    """Registro de accesos al condominio"""
    TIPOS = [
        ('residente', 'Residente'),
        ('visitante', 'Visitante'),
        ('personal', 'Personal'),
        ('vehiculo', 'Vehículo'),
        ('delivery', 'Delivery'),
    ]
    
    tipo = models.CharField(max_length=20, choices=TIPOS)
    residente = models.ForeignKey(Residente, on_delete=models.SET_NULL, null=True, blank=True)
    visitante = models.ForeignKey(Visitante, on_delete=models.SET_NULL, null=True, blank=True)
    vehiculo = models.ForeignKey(Vehiculo, on_delete=models.SET_NULL, null=True, blank=True)
    nombre_persona = models.CharField(max_length=200, blank=True)
    fecha_hora = models.DateTimeField(auto_now_add=True)
    es_entrada = models.BooleanField(default=True)  # True=Entrada, False=Salida
    metodo_acceso = models.CharField(max_length=50, choices=[
        ('tarjeta', 'Tarjeta'),
        ('facial', 'Reconocimiento Facial'),
        ('qr', 'Código QR'),
        ('manual', 'Manual'),
        ('app', 'Aplicación Móvil'),
    ], default='manual')
    camara = models.ForeignKey(Camara, on_delete=models.SET_NULL, null=True, blank=True)
    autorizado = models.BooleanField(default=True)
    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Registro de Acceso'
        verbose_name_plural = 'Registros de Acceso'
        ordering = ['-fecha_hora']

    def __str__(self):
        tipo_acceso = "Entrada" if self.es_entrada else "Salida"
        return f"{tipo_acceso} - {self.nombre_persona or 'N/A'} - {self.fecha_hora.strftime('%d/%m/%Y %H:%M')}"
