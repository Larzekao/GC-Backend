from django.db import models
from django.contrib.contenttypes.models import ContentType
from django.contrib.contenttypes.fields import GenericForeignKey
from accounts.models import TimestampedModel, Usuario, Residente


class ReporteGenerado(TimestampedModel):
    """Reportes generados por el sistema"""
    TIPOS = [
        ('financiero', 'Financiero'),
        ('ocupacion', 'Ocupación'),
        ('mantenimiento', 'Mantenimiento'),
        ('seguridad', 'Seguridad'),
        ('satisfaccion', 'Satisfacción'),
        ('areas_comunes', 'Áreas Comunes'),
        ('morosidad', 'Morosidad'),
        ('inventario', 'Inventario'),
        ('personal', 'Personal'),
        ('visitantes', 'Visitantes'),
        ('personalizado', 'Personalizado'),
    ]
    
    FORMATOS = [
        ('pdf', 'PDF'),
        ('excel', 'Excel'),
        ('csv', 'CSV'),
        ('json', 'JSON'),
    ]
    
    PERIODICIDADES = [
        ('diario', 'Diario'),
        ('semanal', 'Semanal'),
        ('mensual', 'Mensual'),
        ('trimestral', 'Trimestral'),
        ('anual', 'Anual'),
        ('personalizado', 'Personalizado'),
    ]
    
    # Información básica
    nombre = models.CharField(max_length=200)
    tipo = models.CharField(max_length=20, choices=TIPOS)
    descripcion = models.TextField(blank=True)
    
    # Generación
    generado_por = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='reportes_generados')
    fecha_generacion = models.DateTimeField(auto_now_add=True)
    tiempo_generacion = models.DurationField(null=True, blank=True)  # Tiempo que tardó en generar
    
    # Parámetros del reporte
    fecha_desde = models.DateField()
    fecha_hasta = models.DateField()
    filtros = models.JSONField(default=dict, blank=True)  # Filtros aplicados
    parametros = models.JSONField(default=dict, blank=True)  # Parámetros de configuración
    
    # Archivo generado
    formato = models.CharField(max_length=10, choices=FORMATOS, default='pdf')
    archivo = models.FileField(upload_to='reportes/', blank=True, null=True)
    tamaño_archivo = models.PositiveIntegerField(null=True, blank=True)  # En bytes
    
    # Configuración automática
    es_automatico = models.BooleanField(default=False)
    periodicidad = models.CharField(max_length=20, choices=PERIODICIDADES, blank=True)
    proxima_generacion = models.DateTimeField(null=True, blank=True)
    
    # Distribución
    enviar_por_email = models.BooleanField(default=False)
    destinatarios_email = models.JSONField(default=list, blank=True)
    
    # Métricas
    total_registros = models.PositiveIntegerField(default=0)
    veces_descargado = models.PositiveIntegerField(default=0)
    
    # Estado
    completado = models.BooleanField(default=False)
    error_generacion = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Reporte Generado'
        verbose_name_plural = 'Reportes Generados'
        ordering = ['-fecha_generacion']

    def __str__(self):
        return f"{self.nombre} - {self.fecha_generacion.strftime('%d/%m/%Y')}"

    @property
    def tamaño_legible(self):
        if self.tamaño_archivo:
            if self.tamaño_archivo < 1024:
                return f"{self.tamaño_archivo} B"
            elif self.tamaño_archivo < 1024 * 1024:
                return f"{self.tamaño_archivo / 1024:.1f} KB"
            else:
                return f"{self.tamaño_archivo / (1024 * 1024):.1f} MB"
        return "N/A"


class MetricaRendimiento(TimestampedModel):
    """Métricas de rendimiento del sistema"""
    CATEGORIAS = [
        ('financiera', 'Financiera'),
        ('operacional', 'Operacional'),
        ('satisfaccion', 'Satisfacción'),
        ('eficiencia', 'Eficiencia'),
        ('uso_recursos', 'Uso de Recursos'),
        ('seguridad', 'Seguridad'),
        ('mantenimiento', 'Mantenimiento'),
    ]
    
    # Información básica
    nombre = models.CharField(max_length=150)
    categoria = models.CharField(max_length=20, choices=CATEGORIAS)
    descripcion = models.TextField(blank=True)
    
    # Valor de la métrica
    valor_actual = models.DecimalField(max_digits=15, decimal_places=4)
    valor_objetivo = models.DecimalField(max_digits=15, decimal_places=4, null=True, blank=True)
    unidad_medida = models.CharField(max_length=50, blank=True)  # %, $, horas, etc.
    
    # Contexto temporal
    fecha_calculo = models.DateTimeField(auto_now_add=True)
    periodo = models.CharField(max_length=50, blank=True)  # Ej: "2025-01", "Q1-2025"
    
    # Configuración
    es_critica = models.BooleanField(default=False)
    umbral_alerta = models.DecimalField(max_digits=15, decimal_places=4, null=True, blank=True)
    tendencia_esperada = models.CharField(max_length=20, choices=[
        ('ascendente', 'Ascendente'),
        ('descendente', 'Descendente'),
        ('estable', 'Estable')
    ], default='estable')
    
    # Datos adicionales
    datos_calculo = models.JSONField(default=dict, blank=True)  # Datos usados en el cálculo
    notas = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Métrica de Rendimiento'
        verbose_name_plural = 'Métricas de Rendimiento'
        ordering = ['-fecha_calculo']
        unique_together = ('nombre', 'periodo')

    def __str__(self):
        return f"{self.nombre}: {self.valor_actual} {self.unidad_medida} ({self.periodo})"

    @property
    def cumple_objetivo(self):
        if not self.valor_objetivo:
            return None
        
        if self.tendencia_esperada == 'ascendente':
            return self.valor_actual >= self.valor_objetivo
        elif self.tendencia_esperada == 'descendente':
            return self.valor_actual <= self.valor_objetivo
        else:  # estable
            tolerancia = abs(self.valor_objetivo * 0.05)  # 5% de tolerancia
            return abs(self.valor_actual - self.valor_objetivo) <= tolerancia

    @property
    def esta_en_alerta(self):
        if not self.umbral_alerta:
            return False
        
        if self.tendencia_esperada == 'ascendente':
            return self.valor_actual < self.umbral_alerta
        elif self.tendencia_esperada == 'descendente':
            return self.valor_actual > self.umbral_alerta
        else:
            return False


class PrediccionIA(TimestampedModel):
    """Predicciones generadas por IA"""
    MODELOS = [
        ('morosidad', 'Predicción de Morosidad'),
        ('mantenimiento', 'Mantenimiento Predictivo'),
        ('ocupacion', 'Predicción de Ocupación'),
        ('costos', 'Predicción de Costos'),
        ('satisfaccion', 'Predicción de Satisfacción'),
        ('demanda_areas', 'Demanda de Áreas Comunes'),
        ('rotacion', 'Rotación de Residentes'),
    ]
    
    # Información del modelo
    modelo = models.CharField(max_length=20, choices=MODELOS)
    version_modelo = models.CharField(max_length=20, default='1.0')
    algoritmo_usado = models.CharField(max_length=100, blank=True)
    
    # Predicción
    descripcion = models.CharField(max_length=200)
    valor_predicho = models.DecimalField(max_digits=15, decimal_places=4)
    confianza = models.DecimalField(max_digits=5, decimal_places=2)  # Porcentaje de confianza
    
    # Contexto temporal
    fecha_prediccion = models.DateTimeField(auto_now_add=True)
    horizonte_prediccion = models.PositiveIntegerField()  # Días hacia el futuro
    fecha_validacion = models.DateTimeField(null=True, blank=True)
    
    # Datos de entrada
    datos_entrada = models.JSONField(default=dict)  # Datos usados para la predicción
    variables_importantes = models.JSONField(default=list, blank=True)  # Variables más importantes
    
    # Validación
    valor_real = models.DecimalField(max_digits=15, decimal_places=4, null=True, blank=True)
    error_prediccion = models.DecimalField(max_digits=15, decimal_places=4, null=True, blank=True)
    
    # Para recomendaciones
    objeto_prediccion = GenericForeignKey('content_type', 'object_id')  # Residente, Area, etc.
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    
    # Recomendaciones
    recomendaciones = models.JSONField(default=list, blank=True)
    acciones_sugeridas = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Predicción de IA'
        verbose_name_plural = 'Predicciones de IA'
        ordering = ['-fecha_prediccion']

    def __str__(self):
        return f"{self.get_modelo_display()}: {self.descripcion} (Confianza: {self.confianza}%)"

    @property
    def precision_prediccion(self):
        if self.valor_real is not None and self.valor_predicho != 0:
            error_relativo = abs(self.valor_real - self.valor_predicho) / abs(self.valor_predicho)
            return max(0, (1 - error_relativo) * 100)
        return None


class Dashboard(TimestampedModel):
    """Dashboards personalizados"""
    # Información básica
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(blank=True)
    propietario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='dashboards')
    
    # Configuración visual
    configuracion = models.JSONField(default=dict)  # Layout, widgets, filtros, etc.
    es_publico = models.BooleanField(default=False)
    compartido_con = models.ManyToManyField(Usuario, blank=True, related_name='dashboards_compartidos')
    
    # Métricas
    veces_accedido = models.PositiveIntegerField(default=0)
    ultima_visualizacion = models.DateTimeField(null=True, blank=True)
    
    # Actualización automática
    auto_refresh = models.BooleanField(default=True)
    intervalo_refresh = models.PositiveIntegerField(default=300)  # Segundos

    class Meta:
        verbose_name = 'Dashboard'
        verbose_name_plural = 'Dashboards'
        ordering = ['nombre']

    def __str__(self):
        return f"{self.nombre} - {self.propietario.username}"


class AlertaAutomatica(TimestampedModel):
    """Alertas automáticas del sistema"""
    TIPOS = [
        ('metrica', 'Métrica fuera de rango'),
        ('morosidad', 'Morosidad alta'),
        ('mantenimiento', 'Mantenimiento vencido'),
        ('inventario', 'Stock bajo'),
        ('seguridad', 'Evento de seguridad'),
        ('sistema', 'Sistema'),
        ('prediccion', 'Predicción crítica'),
        ('personalizada', 'Personalizada'),
    ]
    
    SEVERIDADES = [
        ('info', 'Información'),
        ('warning', 'Advertencia'),
        ('error', 'Error'),
        ('critical', 'Crítica'),
    ]
    
    ESTADOS = [
        ('activa', 'Activa'),
        ('reconocida', 'Reconocida'),
        ('resuelta', 'Resuelta'),
        ('ignorada', 'Ignorada'),
    ]
    
    # Información básica
    titulo = models.CharField(max_length=200)
    mensaje = models.TextField()
    tipo = models.CharField(max_length=20, choices=TIPOS)
    severidad = models.CharField(max_length=10, choices=SEVERIDADES)
    
    # Estado
    estado = models.CharField(max_length=20, choices=ESTADOS, default='activa')
    fecha_reconocida = models.DateTimeField(null=True, blank=True)
    fecha_resuelta = models.DateTimeField(null=True, blank=True)
    reconocida_por = models.ForeignKey(Usuario, on_delete=models.SET_NULL, null=True, blank=True, related_name='alertas_reconocidas')
    resuelta_por = models.ForeignKey(Usuario, on_delete=models.SET_NULL, null=True, blank=True, related_name='alertas_resueltas')
    
    # Objeto relacionado
    objeto_relacionado = GenericForeignKey('content_type', 'object_id')
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, null=True, blank=True)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    
    # Datos adicionales
    datos_contexto = models.JSONField(default=dict, blank=True)
    acciones_recomendadas = models.TextField(blank=True)
    
    # Notificación
    notificada = models.BooleanField(default=False)
    canales_notificacion = models.JSONField(default=list, blank=True)  # email, sms, push
    
    # Para alertas recurrentes
    es_recurrente = models.BooleanField(default=False)
    condicion_alerta = models.JSONField(default=dict, blank=True)  # Condición que dispara la alerta
    
    # Métricas
    veces_ocurrida = models.PositiveIntegerField(default=1)
    ultima_ocurrencia = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Alerta Automática'
        verbose_name_plural = 'Alertas Automáticas'
        ordering = ['-created_at', '-severidad']

    def __str__(self):
        return f"{self.titulo} ({self.get_severidad_display()})"

    def reconocer(self, usuario):
        """Marca la alerta como reconocida"""
        if self.estado == 'activa':
            self.estado = 'reconocida'
            self.fecha_reconocida = models.DateTimeField(auto_now=True)
            self.reconocida_por = usuario
            self.save()

    def resolver(self, usuario, notas=""):
        """Marca la alerta como resuelta"""
        if self.estado in ['activa', 'reconocida']:
            self.estado = 'resuelta'
            self.fecha_resuelta = models.DateTimeField(auto_now=True)
            self.resuelta_por = usuario
            if notas:
                self.acciones_recomendadas += f"\n\nResolución: {notas}"
            self.save()


class AnalisisComportamiento(TimestampedModel):
    """Análisis de comportamiento de residentes"""
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='analisis_comportamiento')
    periodo = models.CharField(max_length=50)  # Ej: "2025-01", "Q1-2025"
    
    # Métricas de uso
    veces_uso_areas_comunes = models.PositiveIntegerField(default=0)
    areas_mas_usadas = models.JSONField(default=list, blank=True)
    horarios_mas_activos = models.JSONField(default=dict, blank=True)
    
    # Comportamiento financiero
    dias_promedio_pago = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    historial_morosidad = models.JSONField(default=list, blank=True)
    patron_pagos = models.CharField(max_length=50, blank=True)  # temprano, puntual, tardio
    
    # Participación en comunidad
    participacion_eventos = models.DecimalField(max_digits=5, decimal_places=2, default=0)  # Porcentaje
    respuestas_encuestas = models.PositiveIntegerField(default=0)
    interaccion_chat = models.PositiveIntegerField(default=0)
    
    # Solicitudes y quejas
    solicitudes_mantenimiento = models.PositiveIntegerField(default=0)
    quejas_presentadas = models.PositiveIntegerField(default=0)
    satisfaccion_promedio = models.DecimalField(max_digits=3, decimal_places=2, null=True, blank=True)
    
    # Análisis predictivo
    riesgo_morosidad = models.CharField(max_length=20, choices=[
        ('bajo', 'Bajo'),
        ('medio', 'Medio'),
        ('alto', 'Alto')
    ], default='bajo')
    
    probabilidad_rotacion = models.DecimalField(max_digits=5, decimal_places=2, default=0)  # Porcentaje
    
    # Segmentación
    segmento = models.CharField(max_length=50, blank=True)  # premium, standard, básico
    perfil_uso = models.CharField(max_length=50, blank=True)  # activo, moderado, pasivo
    
    # Datos para IA
    datos_calculo = models.JSONField(default=dict, blank=True)
    fecha_calculo = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Análisis de Comportamiento'
        verbose_name_plural = 'Análisis de Comportamiento'
        unique_together = ('residente', 'periodo')
        ordering = ['-fecha_calculo']

    def __str__(self):
        return f"Análisis {self.residente.nombre_completo} - {self.periodo}"
