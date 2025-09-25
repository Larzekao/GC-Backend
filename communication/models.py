from django.db import models
from accounts.models import TimestampedModel, Usuario, Residente


class Comunicado(TimestampedModel):
    """Comunicados y avisos del condominio"""
    TIPOS = [
        ('informativo', 'Informativo'),
        ('urgente', 'Urgente'),
        ('mantenimiento', 'Mantenimiento'),
        ('reunion', 'Reunión'),
        ('evento', 'Evento'),
        ('seguridad', 'Seguridad'),
        ('financiero', 'Financiero'),
        ('otro', 'Otro'),
    ]
    
    PRIORIDADES = [
        ('baja', 'Baja'),
        ('media', 'Media'),
        ('alta', 'Alta'),
        ('critica', 'Crítica'),
    ]
    
    CANALES = [
        ('email', 'Email'),
        ('sms', 'SMS'),
        ('app', 'Aplicación Móvil'),
        ('cartelera', 'Cartelera'),
        ('whatsapp', 'WhatsApp'),
    ]
    
    # Información básica
    titulo = models.CharField(max_length=200)
    contenido = models.TextField()
    tipo = models.CharField(max_length=20, choices=TIPOS, default='informativo')
    prioridad = models.CharField(max_length=10, choices=PRIORIDADES, default='media')
    
    # Autor y publicación
    autor = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='comunicados')
    fecha_publicacion = models.DateTimeField(auto_now_add=True)
    fecha_vencimiento = models.DateTimeField(null=True, blank=True)
    activo = models.BooleanField(default=True)
    
    # Configuración de envío
    canales_envio = models.JSONField(default=list, blank=True)  # Lista de canales seleccionados
    enviar_a_todos = models.BooleanField(default=True)
    dirigido_a = models.ManyToManyField(Residente, blank=True, related_name='comunicados_recibidos')
    
    # Archivos adjuntos
    imagen = models.ImageField(upload_to='comunicados/', blank=True, null=True)
    archivo_adjunto = models.FileField(upload_to='comunicados/archivos/', blank=True, null=True)
    
    # Métricas
    total_enviados = models.PositiveIntegerField(default=0)
    total_leidos = models.PositiveIntegerField(default=0)
    total_respondidos = models.PositiveIntegerField(default=0)
    
    # Estado de envío
    enviado = models.BooleanField(default=False)
    fecha_envio = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Comunicado'
        verbose_name_plural = 'Comunicados'
        ordering = ['-fecha_publicacion']

    def __str__(self):
        return f"{self.titulo} ({self.get_tipo_display()})"

    @property
    def porcentaje_leidos(self):
        if self.total_enviados > 0:
            return (self.total_leidos / self.total_enviados) * 100
        return 0

    @property
    def esta_vencido(self):
        from django.utils import timezone
        if self.fecha_vencimiento:
            return timezone.now() > self.fecha_vencimiento
        return False


class NotificacionPush(TimestampedModel):
    """Notificaciones push para la aplicación móvil"""
    TIPOS = [
        ('visitante', 'Visitante en Puerta'),
        ('pago', 'Recordatorio de Pago'),
        ('mantenimiento', 'Mantenimiento Programado'),
        ('emergencia', 'Emergencia'),
        ('reserva', 'Confirmación de Reserva'),
        ('evento', 'Evento/Reunión'),
        ('seguridad', 'Alerta de Seguridad'),
        ('sistema', 'Sistema'),
        ('otro', 'Otro'),
    ]
    
    ESTADOS = [
        ('pendiente', 'Pendiente'),
        ('enviada', 'Enviada'),
        ('entregada', 'Entregada'),
        ('leida', 'Leída'),
        ('error', 'Error'),
    ]
    
    # Destinatario
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='notificaciones')
    
    # Contenido
    titulo = models.CharField(max_length=100)
    mensaje = models.TextField()
    tipo = models.CharField(max_length=20, choices=TIPOS)
    
    # Configuración
    es_critica = models.BooleanField(default=False)
    requiere_accion = models.BooleanField(default=False)
    url_accion = models.URLField(blank=True, null=True)  # Para redirección en app
    
    # Estado
    estado = models.CharField(max_length=20, choices=ESTADOS, default='pendiente')
    fecha_envio = models.DateTimeField(null=True, blank=True)
    fecha_entrega = models.DateTimeField(null=True, blank=True)
    fecha_lectura = models.DateTimeField(null=True, blank=True)
    
    # Información técnica
    device_token = models.CharField(max_length=255, blank=True)
    mensaje_error = models.TextField(blank=True)
    intentos_envio = models.PositiveIntegerField(default=0)
    
    # Datos adicionales
    data_extra = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = 'Notificación Push'
        verbose_name_plural = 'Notificaciones Push'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.titulo} - {self.residente.nombre_completo} ({self.get_estado_display()})"


class ChatMessage(TimestampedModel):
    """Mensajes de chat interno"""
    TIPOS_CHAT = [
        ('admin_residente', 'Administrador-Residente'),
        ('residente_admin', 'Residente-Administrador'),
        ('grupo_edificio', 'Grupo Edificio'),
        ('grupo_general', 'Grupo General'),
        ('soporte', 'Soporte Técnico'),
    ]
    
    # Participantes
    remitente = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='mensajes_enviados')
    destinatario = models.ForeignKey(Usuario, on_delete=models.CASCADE, null=True, blank=True, related_name='mensajes_recibidos')
    
    # Contenido
    mensaje = models.TextField()
    tipo_chat = models.CharField(max_length=20, choices=TIPOS_CHAT)
    
    # Archivos adjuntos
    archivo = models.FileField(upload_to='chat/', blank=True, null=True)
    imagen = models.ImageField(upload_to='chat/imagenes/', blank=True, null=True)
    
    # Estado
    leido = models.BooleanField(default=False)
    fecha_lectura = models.DateTimeField(null=True, blank=True)
    
    # Para mensajes de grupo
    grupo_id = models.CharField(max_length=50, blank=True)  # ID del grupo de chat
    
    # Respuesta a otro mensaje
    respuesta_a = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='respuestas')

    class Meta:
        verbose_name = 'Mensaje de Chat'
        verbose_name_plural = 'Mensajes de Chat'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.remitente.username}: {self.mensaje[:50]}..."

    def marcar_como_leido(self):
        if not self.leido:
            self.leido = True
            from django.utils import timezone
            self.fecha_lectura = timezone.now()
            self.save()


class EncuestaResidentes(TimestampedModel):
    """Encuestas para los residentes"""
    TIPOS = [
        ('satisfaccion', 'Satisfacción'),
        ('propuesta', 'Propuesta'),
        ('votacion', 'Votación'),
        ('opinion', 'Opinión'),
        ('evaluacion', 'Evaluación'),
    ]
    
    ESTADOS = [
        ('borrador', 'Borrador'),
        ('activa', 'Activa'),
        ('finalizada', 'Finalizada'),
        ('cancelada', 'Cancelada'),
    ]
    
    # Información básica
    titulo = models.CharField(max_length=200)
    descripcion = models.TextField()
    tipo = models.CharField(max_length=20, choices=TIPOS, default='opinion')
    
    # Configuración
    creada_por = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='encuestas_creadas')
    fecha_inicio = models.DateTimeField()
    fecha_fin = models.DateTimeField()
    estado = models.CharField(max_length=20, choices=ESTADOS, default='borrador')
    
    # Configuración de participación
    anonima = models.BooleanField(default=False)
    multiple_respuesta = models.BooleanField(default=False)
    obligatoria = models.BooleanField(default=False)
    
    # Dirigida a
    dirigida_a = models.ManyToManyField(Residente, blank=True, related_name='encuestas_dirigidas')
    abierta_a_todos = models.BooleanField(default=True)
    
    # Resultados
    total_invitados = models.PositiveIntegerField(default=0)
    total_respuestas = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = 'Encuesta'
        verbose_name_plural = 'Encuestas'
        ordering = ['-fecha_inicio']

    def __str__(self):
        return f"{self.titulo} ({self.get_estado_display()})"

    @property
    def porcentaje_participacion(self):
        if self.total_invitados > 0:
            return (self.total_respuestas / self.total_invitados) * 100
        return 0

    @property
    def esta_activa(self):
        from django.utils import timezone
        now = timezone.now()
        return (self.estado == 'activa' and 
                self.fecha_inicio <= now <= self.fecha_fin)


class PreguntaEncuesta(TimestampedModel):
    """Preguntas de las encuestas"""
    TIPOS_PREGUNTA = [
        ('texto_corto', 'Texto Corto'),
        ('texto_largo', 'Texto Largo'),
        ('opcion_multiple', 'Opción Múltiple'),
        ('seleccion_multiple', 'Selección Múltiple'),
        ('escala', 'Escala (1-5)'),
        ('si_no', 'Sí/No'),
        ('fecha', 'Fecha'),
        ('numero', 'Número'),
    ]
    
    encuesta = models.ForeignKey(EncuestaResidentes, on_delete=models.CASCADE, related_name='preguntas')
    texto_pregunta = models.TextField()
    tipo = models.CharField(max_length=20, choices=TIPOS_PREGUNTA)
    orden = models.PositiveIntegerField(default=1)
    obligatoria = models.BooleanField(default=False)
    
    # Para preguntas con opciones
    opciones = models.JSONField(default=list, blank=True)  # Lista de opciones
    
    # Configuración adicional
    ayuda_texto = models.TextField(blank=True)
    valor_minimo = models.IntegerField(null=True, blank=True)
    valor_maximo = models.IntegerField(null=True, blank=True)

    class Meta:
        verbose_name = 'Pregunta de Encuesta'
        verbose_name_plural = 'Preguntas de Encuesta'
        ordering = ['encuesta', 'orden']

    def __str__(self):
        return f"{self.encuesta.titulo} - {self.texto_pregunta[:50]}..."


class RespuestaEncuesta(TimestampedModel):
    """Respuestas a las encuestas"""
    encuesta = models.ForeignKey(EncuestaResidentes, on_delete=models.CASCADE, related_name='respuestas')
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, null=True, blank=True, related_name='respuestas_encuestas')
    
    # Respuestas por pregunta (JSON con estructura: {pregunta_id: respuesta})
    respuestas = models.JSONField(default=dict)
    
    # Metadata
    fecha_respuesta = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    completada = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Respuesta de Encuesta'
        verbose_name_plural = 'Respuestas de Encuesta'
        unique_together = ('encuesta', 'residente')  # Una respuesta por residente por encuesta
        ordering = ['-fecha_respuesta']

    def __str__(self):
        residente_name = self.residente.nombre_completo if self.residente else "Anónimo"
        return f"{self.encuesta.titulo} - {residente_name}"


class EventoCalendario(TimestampedModel):
    """Eventos del calendario del condominio"""
    TIPOS = [
        ('reunion', 'Reunión'),
        ('mantenimiento', 'Mantenimiento'),
        ('evento_social', 'Evento Social'),
        ('capacitacion', 'Capacitación'),
        ('asamblea', 'Asamblea'),
        ('inspeccion', 'Inspección'),
        ('celebracion', 'Celebración'),
        ('otro', 'Otro'),
    ]
    
    # Información básica
    titulo = models.CharField(max_length=200)
    descripcion = models.TextField(blank=True)
    tipo = models.CharField(max_length=20, choices=TIPOS)
    
    # Fecha y hora
    fecha_inicio = models.DateTimeField()
    fecha_fin = models.DateTimeField()
    todo_el_dia = models.BooleanField(default=False)
    
    # Ubicación
    ubicacion = models.CharField(max_length=200, blank=True)
    
    # Organización
    organizador = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='eventos_organizados')
    invitados = models.ManyToManyField(Residente, blank=True, related_name='eventos_invitados')
    publico = models.BooleanField(default=True)  # Visible para todos
    
    # Configuración
    requiere_confirmacion = models.BooleanField(default=False)
    limite_asistentes = models.PositiveIntegerField(null=True, blank=True)
    
    # Recordatorios
    recordatorio_email = models.BooleanField(default=True)
    recordatorio_push = models.BooleanField(default=True)
    minutos_recordatorio = models.PositiveIntegerField(default=60)  # Minutos antes del evento
    
    # Estado
    cancelado = models.BooleanField(default=False)
    motivo_cancelacion = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Evento de Calendario'
        verbose_name_plural = 'Eventos de Calendario'
        ordering = ['fecha_inicio']

    def __str__(self):
        return f"{self.titulo} - {self.fecha_inicio.strftime('%d/%m/%Y %H:%M')}"

    @property
    def total_confirmados(self):
        return self.confirmaciones.filter(confirmado=True).count()

    @property
    def puede_confirmar(self):
        if not self.requiere_confirmacion:
            return False
        if self.limite_asistentes:
            return self.total_confirmados < self.limite_asistentes
        return True


class ConfirmacionEvento(TimestampedModel):
    """Confirmaciones de asistencia a eventos"""
    evento = models.ForeignKey(EventoCalendario, on_delete=models.CASCADE, related_name='confirmaciones')
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='confirmaciones_eventos')
    confirmado = models.BooleanField(default=False)
    numero_acompanantes = models.PositiveIntegerField(default=0)
    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Confirmación de Evento'
        verbose_name_plural = 'Confirmaciones de Evento'
        unique_together = ('evento', 'residente')

    def __str__(self):
        estado = "Confirmado" if self.confirmado else "No confirmado"
        return f"{self.evento.titulo} - {self.residente.nombre_completo} ({estado})"
