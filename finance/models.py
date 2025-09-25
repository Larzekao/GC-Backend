from django.db import models
from django.core.validators import MinValueValidator
from accounts.models import TimestampedModel, Residente


class ConceptoPago(TimestampedModel):
    """Conceptos de pago del condominio"""
    TIPOS = [
        (1, 'Cuota de mantenimiento'),
        (2, 'Multa'),
        (3, 'Reserva de área común'),
        (4, 'Servicio adicional'),
        (5, 'Reparación'),
        (6, 'Fondo de reserva'),
        (7, 'Otro'),
    ]
    
    FRECUENCIAS = [
        ('mensual', 'Mensual'),
        ('trimestral', 'Trimestral'),
        ('semestral', 'Semestral'),
        ('anual', 'Anual'),
        ('unico', 'Único'),
    ]
    
    nombre = models.CharField(max_length=150)
    tipo = models.PositiveSmallIntegerField(choices=TIPOS)
    descripcion = models.TextField(blank=True)
    monto_base = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)], default=0)
    frecuencia = models.CharField(max_length=20, choices=FRECUENCIAS, default='unico')
    activo = models.BooleanField(default=True)
    
    # Para cuotas automáticas
    es_automatico = models.BooleanField(default=False)
    dia_vencimiento = models.PositiveIntegerField(null=True, blank=True, help_text="Día del mes de vencimiento")
    
    # Para multas
    es_multa = models.BooleanField(default=False)
    dias_gracia = models.PositiveIntegerField(default=0)
    porcentaje_recargo = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    class Meta:
        verbose_name = 'Concepto de Pago'
        verbose_name_plural = 'Conceptos de Pago'
        ordering = ['tipo', 'nombre']

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_display()})"


class Factura(TimestampedModel):
    """Facturas del condominio"""
    ESTADOS = [
        ('borrador', 'Borrador'),
        ('enviada', 'Enviada'),
        ('pendiente', 'Pendiente'),
        ('pagada', 'Pagada'),
        ('vencida', 'Vencida'),
        ('anulada', 'Anulada'),
    ]
    
    TIPOS = [
        ('mensual', 'Cuota Mensual'),
        ('extraordinaria', 'Extraordinaria'),
        ('multa', 'Multa'),
        ('servicio', 'Servicio'),
        ('otro', 'Otro'),
    ]
    
    numero_factura = models.CharField(max_length=50, unique=True)
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='facturas')
    tipo = models.CharField(max_length=20, choices=TIPOS, default='mensual')
    fecha_emision = models.DateField(auto_now_add=True)
    fecha_vencimiento = models.DateField()
    fecha_pago = models.DateField(null=True, blank=True)
    
    # Montos
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)], default=0)
    descuento = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)], default=0)
    recargo = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)], default=0)
    monto_total = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    
    estado = models.CharField(max_length=20, choices=ESTADOS, default='borrador')
    notas = models.TextField(blank=True)
    
    # Información de pago
    metodo_pago = models.CharField(max_length=50, blank=True)
    referencia_pago = models.CharField(max_length=150, blank=True)
    comprobante_pago = models.FileField(upload_to='comprobantes/', blank=True, null=True)
    
    # Para envío por email
    enviada_por_email = models.BooleanField(default=False)
    fecha_envio_email = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Factura'
        verbose_name_plural = 'Facturas'
        ordering = ['-fecha_emision']

    def __str__(self):
        return f"Factura {self.numero_factura} - {self.residente.nombre_completo}"

    def save(self, *args, **kwargs):
        # Generar número de factura si no existe
        if not self.numero_factura:
            from datetime import date
            year = date.today().year
            last_factura = Factura.objects.filter(
                numero_factura__startswith=f"F{year}"
            ).order_by('-numero_factura').first()
            
            if last_factura:
                last_number = int(last_factura.numero_factura.split('-')[1])
                new_number = last_number + 1
            else:
                new_number = 1
                
            self.numero_factura = f"F{year}-{new_number:06d}"
        
        # Calcular total si no está establecido
        if not self.monto_total:
            self.monto_total = self.subtotal - self.descuento + self.recargo
            
        super().save(*args, **kwargs)

    @property
    def esta_vencida(self):
        from datetime import date
        return self.estado in ['pendiente', 'enviada'] and self.fecha_vencimiento < date.today()

    @property
    def dias_vencimiento(self):
        from datetime import date
        if self.esta_vencida:
            return (date.today() - self.fecha_vencimiento).days
        return 0


class DetalleFactura(TimestampedModel):
    """Detalles de las facturas"""
    factura = models.ForeignKey(Factura, on_delete=models.CASCADE, related_name='detalles')
    concepto = models.ForeignKey(ConceptoPago, on_delete=models.PROTECT, related_name='detalles')
    descripcion = models.CharField(max_length=255, blank=True)
    cantidad = models.PositiveIntegerField(default=1)
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)
    descuento = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = 'Detalle de Factura'
        verbose_name_plural = 'Detalles de Factura'

    def save(self, *args, **kwargs):
        # Calcular subtotal automáticamente
        self.subtotal = (self.cantidad * self.precio_unitario) - self.descuento
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.concepto.nombre} - {self.factura.numero_factura}"


class Pago(TimestampedModel):
    """Registro de pagos recibidos"""
    METODOS = [
        ('efectivo', 'Efectivo'),
        ('transferencia', 'Transferencia Bancaria'),
        ('deposito', 'Depósito Bancario'),
        ('tarjeta', 'Tarjeta de Crédito/Débito'),
        ('cheque', 'Cheque'),
        ('app_movil', 'App Móvil'),
        ('otro', 'Otro'),
    ]
    
    ESTADOS = [
        ('pendiente', 'Pendiente'),
        ('confirmado', 'Confirmado'),
        ('rechazado', 'Rechazado'),
        ('reembolsado', 'Reembolsado'),
    ]
    
    factura = models.ForeignKey(Factura, on_delete=models.CASCADE, related_name='pagos')
    numero_recibo = models.CharField(max_length=50, unique=True)
    fecha_pago = models.DateField()
    monto = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    metodo_pago = models.CharField(max_length=20, choices=METODOS)
    referencia = models.CharField(max_length=150, blank=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='pendiente')
    
    # Información bancaria
    banco = models.CharField(max_length=100, blank=True)
    numero_cuenta = models.CharField(max_length=50, blank=True)
    numero_cheque = models.CharField(max_length=50, blank=True)
    
    # Archivos
    comprobante = models.FileField(upload_to='pagos/', blank=True, null=True)
    
    # Información adicional
    observaciones = models.TextField(blank=True)
    procesado_por = models.CharField(max_length=150, blank=True)

    class Meta:
        verbose_name = 'Pago'
        verbose_name_plural = 'Pagos'
        ordering = ['-fecha_pago']

    def __str__(self):
        return f"Pago {self.numero_recibo} - {self.factura.numero_factura}"

    def save(self, *args, **kwargs):
        # Generar número de recibo si no existe
        if not self.numero_recibo:
            from datetime import date
            year = date.today().year
            last_pago = Pago.objects.filter(
                numero_recibo__startswith=f"R{year}"
            ).order_by('-numero_recibo').first()
            
            if last_pago:
                last_number = int(last_pago.numero_recibo.split('-')[1])
                new_number = last_number + 1
            else:
                new_number = 1
                
            self.numero_recibo = f"R{year}-{new_number:06d}"
            
        super().save(*args, **kwargs)


class Presupuesto(TimestampedModel):
    """Presupuestos anuales del condominio"""
    año = models.PositiveIntegerField(unique=True)
    descripcion = models.TextField(blank=True)
    monto_total_ingresos = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    monto_total_gastos = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    aprobado = models.BooleanField(default=False)
    fecha_aprobacion = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = 'Presupuesto'
        verbose_name_plural = 'Presupuestos'
        ordering = ['-año']

    def __str__(self):
        return f"Presupuesto {self.año}"

    @property
    def resultado(self):
        return self.monto_total_ingresos - self.monto_total_gastos


class CategoriaPresupuesto(TimestampedModel):
    """Categorías del presupuesto"""
    TIPOS = [
        ('ingreso', 'Ingreso'),
        ('gasto', 'Gasto'),
    ]
    
    nombre = models.CharField(max_length=150)
    tipo = models.CharField(max_length=10, choices=TIPOS)
    descripcion = models.TextField(blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Categoría de Presupuesto'
        verbose_name_plural = 'Categorías de Presupuesto'
        ordering = ['tipo', 'nombre']

    def __str__(self):
        return f"{self.nombre} ({self.get_tipo_display()})"


class DetallePresupuesto(TimestampedModel):
    """Detalles del presupuesto por categoría"""
    presupuesto = models.ForeignKey(Presupuesto, on_delete=models.CASCADE, related_name='detalles')
    categoria = models.ForeignKey(CategoriaPresupuesto, on_delete=models.CASCADE)
    descripcion = models.CharField(max_length=255)
    monto_presupuestado = models.DecimalField(max_digits=12, decimal_places=2)
    monto_ejecutado = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    class Meta:
        unique_together = ('presupuesto', 'categoria', 'descripcion')
        verbose_name = 'Detalle de Presupuesto'
        verbose_name_plural = 'Detalles de Presupuesto'

    def __str__(self):
        return f"{self.presupuesto.año} - {self.categoria.nombre}: {self.descripcion}"

    @property
    def porcentaje_ejecucion(self):
        if self.monto_presupuestado > 0:
            return (self.monto_ejecutado / self.monto_presupuestado) * 100
        return 0


class EstadoCuenta(TimestampedModel):
    """Estado de cuenta por residente"""
    residente = models.ForeignKey(Residente, on_delete=models.CASCADE, related_name='estados_cuenta')
    periodo = models.CharField(max_length=20)  # Ej: "2025-01", "2025-Q1"
    saldo_anterior = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_cargos = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_pagos = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    saldo_actual = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fecha_corte = models.DateField()
    
    class Meta:
        unique_together = ('residente', 'periodo')
        verbose_name = 'Estado de Cuenta'
        verbose_name_plural = 'Estados de Cuenta'
        ordering = ['-fecha_corte']

    def __str__(self):
        return f"Estado {self.periodo} - {self.residente.nombre_completo}"
