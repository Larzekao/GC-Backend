from rest_framework import serializers
from .models import ConceptoPago, Factura, DetalleFactura, Pago, EstadoCuenta, Presupuesto, CategoriaPresupuesto, DetallePresupuesto


class ConceptoPagoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConceptoPago
        fields = '__all__'


class DetalleFacturaSerializer(serializers.ModelSerializer):
    factura = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = DetalleFactura
        fields = '__all__'


class ResidenteBasicoSerializer(serializers.Serializer):
    """Serializer básico para información del residente en facturas"""
    id = serializers.IntegerField(read_only=True)
    nombre_completo = serializers.CharField(read_only=True)
    telefono_principal = serializers.CharField(read_only=True)
    email_principal = serializers.CharField(read_only=True)
    residencia = serializers.SerializerMethodField()
    
    def get_residencia(self, obj):
        if hasattr(obj, 'residencia') and obj.residencia:
            return {
                'numero_unidad': obj.residencia.numero_unidad,
                'nombre': obj.residencia.nombre
            }
        return None


class FacturaSerializer(serializers.ModelSerializer):
    numero_factura = serializers.ReadOnlyField()
    detalles = DetalleFacturaSerializer(many=True, required=False)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    monto_total = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    residente = ResidenteBasicoSerializer(read_only=True)
    esta_vencida = serializers.ReadOnlyField()
    dias_vencimiento = serializers.ReadOnlyField()
    total_pagado = serializers.SerializerMethodField()
    saldo_pendiente = serializers.SerializerMethodField()
    
    class Meta:
        model = Factura
        fields = '__all__'
    
    def get_total_pagado(self, obj):
        """Calcular total pagado de los pagos confirmados"""
        return sum(
            pago.monto for pago in obj.pagos.filter(estado='confirmado')
        )
    
    def get_saldo_pendiente(self, obj):
        """Calcular saldo pendiente"""
        total_pagado = self.get_total_pagado(obj)
        return obj.monto_total - total_pagado

    def create(self, validated_data):
        detalles_data = validated_data.pop('detalles', [])
        # allow caller to provide subtotal/monto_total; otherwise compute from detalles
        provided_subtotal = validated_data.pop('subtotal', None)
        provided_monto_total = validated_data.pop('monto_total', None)

        factura = Factura.objects.create(**validated_data)
        for detalle in detalles_data:
            DetalleFactura.objects.create(factura=factura, **detalle)

        detalles = factura.detalles.all()
        if provided_subtotal is not None:
            factura.subtotal = provided_subtotal
        else:
            factura.subtotal = sum([d.subtotal for d in detalles]) if detalles else factura.subtotal

        if provided_monto_total is not None:
            factura.monto_total = provided_monto_total
        else:
            factura.monto_total = factura.subtotal - factura.descuento + factura.recargo

        factura.save()
        return factura


class PagoSerializer(serializers.ModelSerializer):
    numero_recibo = serializers.ReadOnlyField()
    factura_detalle = serializers.SerializerMethodField()

    class Meta:
        model = Pago
        fields = '__all__'
        
    def get_factura_detalle(self, obj):
        """Incluir datos básicos de la factura y residente"""
        if obj.factura:
            factura_data = {
                'numero_factura': obj.factura.numero_factura,
                'tipo': obj.factura.tipo,
            }
            
            # Agregar datos del residente si existe
            if hasattr(obj.factura, 'residente') and obj.factura.residente:
                factura_data['residente'] = {
                    'nombre_completo': obj.factura.residente.nombre_completo,
                }
                
                # Agregar datos de residencia si existe
                if hasattr(obj.factura.residente, 'residencia') and obj.factura.residente.residencia:
                    factura_data['residente']['residencia'] = {
                        'numero_unidad': obj.factura.residente.residencia.numero_unidad,
                    }
            
            return factura_data
        return None
        
    def to_representation(self, instance):
        """Personalizar la representación para incluir factura_detalle como factura"""
        representation = super().to_representation(instance)
        
        # Reemplazar el campo factura (que es solo el ID) con los detalles completos
        if 'factura_detalle' in representation:
            representation['factura'] = representation.pop('factura_detalle')
            
        return representation

    def validate(self, data):
        factura = data.get('factura')
        monto = data.get('monto')
        if factura and monto:
            # factura may be a PK if the field hasn't been converted yet; ensure instance
            from .models import Factura as FacturaModel
            if not hasattr(factura, 'monto_total'):
                try:
                    factura = FacturaModel.objects.get(pk=factura)
                except FacturaModel.DoesNotExist:
                    raise serializers.ValidationError({'factura': 'Factura no encontrada.'})

            # No permitir que el pago sea mayor al monto_total de la factura
            from decimal import Decimal, InvalidOperation
            try:
                monto_dec = monto if isinstance(monto, Decimal) else Decimal(str(monto))
            except InvalidOperation:
                raise serializers.ValidationError({'monto': 'Monto inválido.'})

            monto_factura = factura.monto_total if isinstance(factura.monto_total, Decimal) else Decimal(str(factura.monto_total))

            if monto_dec > monto_factura:
                raise serializers.ValidationError({'monto': 'El monto del pago no puede exceder el monto de la factura.'})
        return data


class EstadoCuentaSerializer(serializers.ModelSerializer):
    class Meta:
        model = EstadoCuenta
        fields = '__all__'


class CategoriaPresupuestoSerializer(serializers.ModelSerializer):
    class Meta:
        model = CategoriaPresupuesto
        fields = '__all__'


class DetallePresupuestoSerializer(serializers.ModelSerializer):
    categoria_info = CategoriaPresupuestoSerializer(source='categoria', read_only=True)
    porcentaje_ejecucion = serializers.ReadOnlyField()

    class Meta:
        model = DetallePresupuesto
        fields = '__all__'


class PresupuestoSerializer(serializers.ModelSerializer):
    detalles = DetallePresupuestoSerializer(many=True, read_only=True)
    resultado = serializers.ReadOnlyField()

    class Meta:
        model = Presupuesto
        fields = '__all__'
