from rest_framework import viewsets, filters, status, permissions
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.decorators import action
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django_filters.rest_framework import DjangoFilterBackend

from .models import ConceptoPago, Factura, Pago, EstadoCuenta, Presupuesto, CategoriaPresupuesto, DetallePresupuesto
from .serializers import (
	ConceptoPagoSerializer,
	FacturaSerializer,
	PagoSerializer,
	EstadoCuentaSerializer,
	PresupuestoSerializer,
	CategoriaPresupuestoSerializer,
	DetallePresupuestoSerializer,
)
from .permissions import user_in_tesoreria, can_confirm_payments


class ConceptoPagoViewSet(viewsets.ModelViewSet):
	queryset = ConceptoPago.objects.all()
	serializer_class = ConceptoPagoSerializer
	permission_classes = [IsAuthenticated]
	filter_backends = [filters.SearchFilter]
	search_fields = ['nombre', 'descripcion']


class FacturaViewSet(viewsets.ModelViewSet):
	queryset = Factura.objects.all().select_related('residente', 'residente__residencia').prefetch_related('pagos')
	serializer_class = FacturaSerializer
	permission_classes = [IsAuthenticated]
	filter_backends = [filters.SearchFilter]
	search_fields = ['numero_factura', 'residente__usuario__username', 'residente__nombre', 'residente__apellido']

	def list(self, request, *args, **kwargs):
		"""Lista de facturas con información actualizada de pagos"""
		queryset = self.filter_queryset(self.get_queryset())
		
		# Actualizar estados de facturas vencidas
		from datetime import date
		facturas_vencidas = queryset.filter(
			estado__in=['pendiente', 'enviada'],
			fecha_vencimiento__lt=date.today()
		)
		facturas_vencidas.update(estado='vencida')
		
		# Refrescar el queryset después de la actualización
		queryset = self.filter_queryset(self.get_queryset())
		
		page = self.paginate_queryset(queryset)
		if page is not None:
			serializer = self.get_serializer(page, many=True)
			return self.get_paginated_response(serializer.data)

		serializer = self.get_serializer(queryset, many=True)
		return Response(serializer.data)

	def create(self, request, *args, **kwargs):
		# allow creation with nested detalles handled separately
		serializer = self.get_serializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		self.perform_create(serializer)
		headers = self.get_success_headers(serializer.data)
		return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

	@action(detail=True, methods=['post'])
	def enviar_por_email(self, request, pk=None):
		"""Enviar factura por email al residente"""
		factura = self.get_object()
		residente = factura.residente
		
		# Validar que el residente tenga email
		email = residente.email_principal
		if not email:
			return Response({
				'error': 'El residente no tiene email registrado'
			}, status=status.HTTP_400_BAD_REQUEST)

		try:
			from django.core.mail import send_mail
			from django.conf import settings
			from datetime import datetime

			subject = f'Factura {factura.numero_factura} - Condominio'
			message = f"""
			Estimado/a {residente.nombre_completo},

			Se ha emitido la factura {factura.numero_factura} por un monto de Bs. {factura.monto_total}.
			
			Fecha de emisión: {factura.fecha_emision.strftime('%d/%m/%Y')}
			Fecha de vencimiento: {factura.fecha_vencimiento.strftime('%d/%m/%Y')}
			
			Por favor, realice el pago antes de la fecha de vencimiento.
			
			Saludos cordiales,
			Administración del Condominio
			"""

			send_mail(
				subject,
				message,
				settings.DEFAULT_FROM_EMAIL,
				[email],
				fail_silently=False,
			)

			# Actualizar estado de envío
			factura.enviada_por_email = True
			factura.fecha_envio_email = datetime.now()
			factura.save()

			return Response({
				'message': f'Factura enviada exitosamente a {email}',
				'data': self.get_serializer(factura).data
			})

		except Exception as e:
			return Response({
				'error': f'Error al enviar email: {str(e)}'
			}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

	@action(detail=True, methods=['get'])
	def detalles(self, request, pk=None):
		"""Obtener detalles completos de una factura incluyendo detalles de conceptos y pagos"""
		factura = self.get_object()
		
		try:
			# Obtener detalles de la factura
			detalles_factura = factura.detalles.select_related('concepto').all()
			
			# Obtener pagos asociados
			pagos_factura = factura.pagos.all().order_by('-fecha_pago')
			
			# Calcular información de pago
			total_pagado = sum(pago.monto for pago in pagos_factura if pago.estado == 'confirmado')
			saldo_pendiente = factura.monto_total - total_pagado
			
			detalles_data = []
			for detalle in detalles_factura:
				detalles_data.append({
					'id': detalle.id,
					'concepto': {
						'id': detalle.concepto.id,
						'nombre': detalle.concepto.nombre,
						'tipo': detalle.concepto.get_tipo_display(),
						'descripcion': detalle.concepto.descripcion,
					},
					'descripcion': detalle.descripcion,
					'cantidad': detalle.cantidad,
					'precio_unitario': str(detalle.precio_unitario),
					'descuento': str(detalle.descuento),
					'subtotal': str(detalle.subtotal),
				})
			
			pagos_data = []
			for pago in pagos_factura:
				pagos_data.append({
					'id': pago.id,
					'numero_recibo': pago.numero_recibo,
					'fecha_pago': pago.fecha_pago,
					'monto': str(pago.monto),
					'metodo_pago': pago.get_metodo_pago_display(),
					'referencia': pago.referencia,
					'estado': pago.get_estado_display(),
					'banco': pago.banco,
					'observaciones': pago.observaciones,
				})
			
			response_data = {
				'factura': {
					'id': factura.id,
					'numero_factura': factura.numero_factura,
					'tipo': factura.get_tipo_display(),
					'fecha_emision': factura.fecha_emision,
					'fecha_vencimiento': factura.fecha_vencimiento,
					'fecha_pago': factura.fecha_pago,
					'subtotal': str(factura.subtotal),
					'descuento': str(factura.descuento),
					'recargo': str(factura.recargo),
					'monto_total': str(factura.monto_total),
					'estado': factura.get_estado_display(),
					'notas': factura.notas,
					'esta_vencida': factura.esta_vencida,
					'dias_vencimiento': factura.dias_vencimiento if factura.esta_vencida else 0,
				},
				'residente': {
					'id': factura.residente.id,
					'nombre_completo': factura.residente.nombre_completo,
					'telefono': factura.residente.telefono_principal,
					'email': factura.residente.email_principal,
					'residencia': {
						'numero_unidad': factura.residente.residencia.numero_unidad,
						'nombre': factura.residente.residencia.nombre,
					} if factura.residente.residencia else None,
				},
				'detalles': detalles_data,
				'pagos': pagos_data,
				'resumen_pagos': {
					'total_pagado': str(total_pagado),
					'saldo_pendiente': str(saldo_pendiente),
					'puede_pagar': saldo_pendiente > 0 and factura.estado in ['pendiente', 'enviada'],
				}
			}
			
			return Response(response_data)
			
		except Exception as e:
			return Response({
				'error': f'Error obteniendo detalles de factura: {str(e)}'
			}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

	@action(detail=False, methods=['POST'], permission_classes=[IsAuthenticated], url_path='generar-masiva', url_name='generar_masiva')
	def generar_masiva(self, request):
		"""Generar facturas para múltiples residentes de forma masiva"""
		from accounts.permissions import IsAdmin
		from accounts.models import Residente, Usuario
		from datetime import date, datetime
		from decimal import Decimal
		
		# Solo administradores pueden generar facturas masivamente
		if not (request.user.is_staff or request.user.is_superuser or
				request.user.groups.filter(name__in=['ADMIN']).exists()):
			return Response({
				'error': 'Sin permisos para generar facturas masivas'
			}, status=status.HTTP_403_FORBIDDEN)

		try:
			# Obtener parámetros del request
			mes = request.data.get('mes', date.today().month)
			año = request.data.get('año', date.today().year)
			tipo_factura = request.data.get('tipo', 'mensual')  # mensual, extraordinaria, etc.
			concepto_ids = request.data.get('conceptos', [])  # Lista de IDs de conceptos
			fecha_vencimiento = request.data.get('fecha_vencimiento')
			notas = request.data.get('notas', '')
			
			# Validaciones
			if not concepto_ids:
				return Response({
					'error': 'Se requiere al menos un concepto de pago'
				}, status=status.HTTP_400_BAD_REQUEST)

			if fecha_vencimiento:
				try:
					fecha_vencimiento = datetime.strptime(fecha_vencimiento, '%Y-%m-%d').date()
				except ValueError:
					return Response({
						'error': 'Formato de fecha de vencimiento inválido (YYYY-MM-DD)'
					}, status=status.HTTP_400_BAD_REQUEST)
			else:
				# Fecha de vencimiento por defecto: 15 días desde hoy
				from datetime import timedelta
				fecha_vencimiento = date.today() + timedelta(days=15)

			# Obtener conceptos de pago
			conceptos = ConceptoPago.objects.filter(id__in=concepto_ids, activo=True)
			if not conceptos.exists():
				return Response({
					'error': 'No se encontraron conceptos válidos'
				}, status=status.HTTP_400_BAD_REQUEST)

			# Obtener residentes activos - incluir tanto tabla Residente como usuarios con rol residente
			from django.contrib.auth.models import Group
			from accounts.models import Usuario, Residencia
			
			residentes = []
			
			# 1. Residentes de la tabla
			residentes_tabla = Residente.objects.filter(estado=True)
			residentes.extend(list(residentes_tabla))
			
			# 2. Usuarios con rol de residente que no están en la tabla
			grupos_residente = Group.objects.filter(name__iexact='residente')
			usuarios_residente = Usuario.objects.filter(
				groups__in=grupos_residente,
				is_active=True
			).exclude(
				id__in=residentes_tabla.filter(usuario__isnull=False).values_list('usuario_id', flat=True)
			)
			
			# Crear residentes temporales para usuarios sin registro en tabla
			for usuario in usuarios_residente:
				# Buscar o crear residencia temporal
				residencia_default, created = Residencia.objects.get_or_create(
					numero_unidad='TEMP',
					defaults={
						'nombre': 'Residencia Temporal',
						'descripcion': 'Residencia temporal para usuarios sin residencia asignada',
						'direccion': 'Sin dirección específica',
						'estado': 'habitada'
					}
				)
				
				# Crear residente temporal
				residente_temp = Residente.objects.create(
					usuario=usuario,
					residencia=residencia_default,
					tipo='residente_usuario',
					estado=True
				)
				residentes.append(residente_temp)
			
			if not residentes:
				return Response({
					'error': 'No se encontraron residentes activos'
				}, status=status.HTTP_404_NOT_FOUND)

			facturas_creadas = []
			errores = []

			# Generar factura para cada residente
			for residente in residentes:
				try:
					# Verificar si ya existe una factura del mismo tipo para este período
					exists = Factura.objects.filter(
						residente=residente,
						tipo=tipo_factura,
						fecha_emision__month=mes,
						fecha_emision__year=año
					).exists()

					if exists:
						errores.append(f"Ya existe factura {tipo_factura} para {residente.nombre_completo} en {mes}/{año}")
						continue

					# Crear la factura
					factura_data = {
						'residente': residente,
						'tipo': tipo_factura,
						'fecha_vencimiento': fecha_vencimiento,
						'notas': notas,
						'estado': 'pendiente'
					}

					factura = Factura.objects.create(**factura_data)
					
					# Calcular subtotal
					subtotal = Decimal('0.00')

					# Crear detalles de la factura
					for concepto in conceptos:
						detalle_data = {
							'factura': factura,
							'concepto': concepto,
							'descripcion': f"{concepto.nombre} - {mes:02d}/{año}",
							'cantidad': 1,
							'precio_unitario': concepto.monto_base,
							'descuento': Decimal('0.00')
						}
						
						from .models import DetalleFactura
						detalle = DetalleFactura.objects.create(**detalle_data)
						subtotal += detalle.subtotal

					# Actualizar totales de la factura
					factura.subtotal = subtotal
					factura.monto_total = subtotal  # Sin descuentos ni recargos por defecto
					factura.save()

					facturas_creadas.append({
						'factura_id': factura.id,
						'numero_factura': factura.numero_factura,
						'residente': residente.nombre_completo,
						'monto_total': str(factura.monto_total)
					})

				except Exception as e:
					errores.append(f"Error generando factura para {residente.nombre_completo}: {str(e)}")
					continue

			return Response({
				'message': f'Proceso completado. {len(facturas_creadas)} facturas generadas.',
				'facturas_creadas': len(facturas_creadas),
				'errores': len(errores),
				'facturas': facturas_creadas,
				'errores_detalle': errores[:10]  # Limitar a 10 errores para no sobrecargar
			}, status=status.HTTP_201_CREATED)

		except Exception as e:
			return Response({
				'error': f'Error generando facturas masivas: {str(e)}'
			}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

	@action(detail=False, methods=['POST'], permission_classes=[IsAuthenticated], url_path='generar-individual', url_name='generar_individual')
	def generar_individual(self, request):
		"""Generar factura para un residente específico"""
		from accounts.models import Residente, Usuario
		from datetime import date, datetime
		from decimal import Decimal
		from django.contrib.auth.models import Group
		
		# Solo administradores pueden generar facturas
		if not (request.user.is_staff or request.user.is_superuser or
				request.user.groups.filter(name__in=['ADMIN']).exists()):
			return Response({
				'error': 'Sin permisos para generar facturas'
			}, status=status.HTTP_403_FORBIDDEN)

		try:
			# Obtener parámetros del request
			residente_id = request.data.get('residente_id')
			tipo_factura = request.data.get('tipo', 'mensual')
			fecha_vencimiento = request.data.get('fecha_vencimiento')
			notas = request.data.get('notas', '')
			detalles = request.data.get('detalles', [])  # Lista de detalles personalizados

			# Validaciones
			if not residente_id:
				return Response({
					'error': 'Se requiere residente_id'
				}, status=status.HTTP_400_BAD_REQUEST)

			if not detalles:
				return Response({
					'error': 'Se requiere al menos un detalle de factura'
				}, status=status.HTTP_400_BAD_REQUEST)

			# Buscar residente - puede ser ID normal o user_X (usuario con rol)
			residente = None
			if isinstance(residente_id, str) and residente_id.startswith('user_'):
				# Es un usuario con rol de residente
				try:
					user_id = int(residente_id.replace('user_', ''))
					usuario = Usuario.objects.get(id=user_id, is_active=True)
					
					# Verificar que tenga rol de residente
					grupos_residente = Group.objects.filter(name__iexact='residente')
					if not usuario.groups.filter(id__in=grupos_residente).exists():
						return Response({
							'error': 'El usuario no tiene rol de residente'
						}, status=status.HTTP_400_BAD_REQUEST)
					
					# Crear residente temporal para la factura
					# Primero verificar si ya existe un residente asociado
					try:
						residente = Residente.objects.get(usuario=usuario, estado=True)
					except Residente.DoesNotExist:
						# Crear un residente temporal basado en el usuario
						from accounts.models import Residencia
						
						# Buscar o crear residencia por defecto
						residencia_default, created = Residencia.objects.get_or_create(
							numero_unidad='TEMP',
							defaults={
								'nombre': 'Residencia Temporal',
								'descripcion': 'Residencia temporal para usuarios sin residencia asignada',
								'direccion': 'Sin dirección específica',
								'estado': 'habitada'
							}
						)
						
						residente = Residente.objects.create(
							usuario=usuario,
							residencia=residencia_default,
							tipo='residente_usuario',
							estado=True
						)
						
				except (ValueError, Usuario.DoesNotExist):
					return Response({
						'error': 'Usuario no encontrado o inactivo'
					}, status=status.HTTP_404_NOT_FOUND)
			else:
				# Es un ID normal de la tabla residente
				try:
					residente = Residente.objects.get(id=residente_id, estado=True)
				except Residente.DoesNotExist:
					return Response({
						'error': 'Residente no encontrado o inactivo'
					}, status=status.HTTP_404_NOT_FOUND)

			if fecha_vencimiento:
				try:
					fecha_vencimiento = datetime.strptime(fecha_vencimiento, '%Y-%m-%d').date()
				except ValueError:
					return Response({
						'error': 'Formato de fecha de vencimiento inválido (YYYY-MM-DD)'
					}, status=status.HTTP_400_BAD_REQUEST)
			else:
				# Fecha de vencimiento por defecto: 15 días desde hoy
				from datetime import timedelta
				fecha_vencimiento = date.today() + timedelta(days=15)

			# Crear la factura
			factura_data = {
				'residente': residente,
				'tipo': tipo_factura,
				'fecha_vencimiento': fecha_vencimiento,
				'notas': notas,
				'estado': 'pendiente'
			}

			factura = Factura.objects.create(**factura_data)
			
			# Procesar detalles
			subtotal = Decimal('0.00')
			detalles_creados = []

			for detalle_data in detalles:
				concepto_id = detalle_data.get('concepto_id')
				descripcion_personalizada = detalle_data.get('descripcion', '')
				cantidad = detalle_data.get('cantidad', 1)
				precio_unitario = detalle_data.get('precio_unitario')
				descuento = detalle_data.get('descuento', 0)

				# Validar concepto si se proporciona
				concepto = None
				if concepto_id:
					try:
						concepto = ConceptoPago.objects.get(id=concepto_id, activo=True)
						if not precio_unitario:  # Usar precio del concepto si no se especifica
							precio_unitario = concepto.monto_base
						if not descripcion_personalizada:  # Usar nombre del concepto si no se especifica
							descripcion_personalizada = concepto.nombre
					except ConceptoPago.DoesNotExist:
						return Response({
							'error': f'Concepto {concepto_id} no encontrado'
						}, status=status.HTTP_404_NOT_FOUND)

				# Validaciones de detalle
				if not precio_unitario:
					return Response({
						'error': 'Se requiere precio_unitario para cada detalle'
					}, status=status.HTTP_400_BAD_REQUEST)

				if not descripcion_personalizada:
					return Response({
						'error': 'Se requiere descripción para cada detalle'
					}, status=status.HTTP_400_BAD_REQUEST)

				# Crear detalle de factura
				detalle_factura_data = {
					'factura': factura,
					'concepto': concepto,  # Puede ser None
					'descripcion': descripcion_personalizada,
					'cantidad': cantidad,
					'precio_unitario': Decimal(str(precio_unitario)),
					'descuento': Decimal(str(descuento))
				}
				
				from .models import DetalleFactura
				detalle_factura = DetalleFactura.objects.create(**detalle_factura_data)
				subtotal += detalle_factura.subtotal

				detalles_creados.append({
					'descripcion': detalle_factura.descripcion,
					'cantidad': detalle_factura.cantidad,
					'precio_unitario': str(detalle_factura.precio_unitario),
					'subtotal': str(detalle_factura.subtotal)
				})

			# Aplicar descuentos y recargos a nivel de factura si se proporcionan
			descuento_factura = Decimal(str(request.data.get('descuento', 0)))
			recargo_factura = Decimal(str(request.data.get('recargo', 0)))

			# Actualizar totales de la factura
			factura.subtotal = subtotal
			factura.descuento = descuento_factura
			factura.recargo = recargo_factura
			factura.monto_total = subtotal - descuento_factura + recargo_factura
			factura.save()

			return Response({
				'message': 'Factura generada exitosamente',
				'factura': {
					'id': factura.id,
					'numero_factura': factura.numero_factura,
					'residente': residente.nombre_completo,
					'tipo': factura.tipo,
					'fecha_emision': factura.fecha_emision,
					'fecha_vencimiento': factura.fecha_vencimiento,
					'subtotal': str(factura.subtotal),
					'descuento': str(factura.descuento),
					'recargo': str(factura.recargo),
					'monto_total': str(factura.monto_total),
					'estado': factura.estado,
					'detalles': detalles_creados
				}
			}, status=status.HTTP_201_CREATED)

		except Exception as e:
			return Response({
				'error': f'Error generando factura individual: {str(e)}'
			}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PagoViewSet(viewsets.ModelViewSet):
	queryset = Pago.objects.all().select_related(
		'factura', 
		'factura__residente', 
		'factura__residente__residencia'
	).order_by('-fecha_pago')
	serializer_class = PagoSerializer
	permission_classes = [IsAuthenticated]

	def create(self, request, *args, **kwargs):
		# Proteger que solo usuarios autorizados puedan confirmar pagos al crear
		data = request.data.copy()
		if data.get('estado') == 'confirmado' and not can_confirm_payments(request.user):
			# Forzar pendiente si el usuario no tiene permisos
			data['estado'] = 'pendiente'

		serializer = self.get_serializer(data=data)
		serializer.is_valid(raise_exception=True)
		pago = serializer.save()

		# si el pago está confirmado, actualizar factura
		if pago.estado == 'confirmado':
			factura = pago.factura
			factura.fecha_pago = pago.fecha_pago
			factura.estado = 'pagada'
			factura.referencia_pago = pago.referencia or factura.referencia_pago
			factura.save()

		headers = self.get_success_headers(serializer.data)
		return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

	@action(detail=False, methods=['post'])
	def test_pago_debug(self, request):
		"""Endpoint de debug para probar el pago paso a paso"""
		import logging
		logger = logging.getLogger(__name__)
		
		logger.info("=== TEST PAGO DEBUG ===")
		logger.info(f"Request method: {request.method}")
		logger.info(f"Request data: {request.data}")
		logger.info(f"Request content type: {request.content_type}")
		logger.info(f"Request user: {request.user}")
		logger.info(f"User authenticated: {request.user.is_authenticated}")
		
		return Response({
			'message': 'Debug test successful',
			'received_data': request.data,
			'user': str(request.user),
			'user_authenticated': request.user.is_authenticated,
		}, status=status.HTTP_200_OK)

	@action(detail=False, methods=['post'])
	def pago_en_linea(self, request):
		"""Procesar pago en línea para una factura"""
		import logging
		from datetime import date
		from decimal import Decimal
		
		logger = logging.getLogger(__name__)
		
		try:
			logger.info(f"=== INICIO PAGO EN LÍNEA ===")
			logger.info(f"Datos recibidos: {request.data}")
			logger.info(f"Usuario: {request.user}")
			logger.info(f"Usuario autenticado: {request.user.is_authenticated}")
			
			# Extraer datos básicos
			factura_id = request.data.get('factura_id')
			monto = request.data.get('monto')
			metodo_pago = request.data.get('metodo_pago', 'app_movil')
			referencia = request.data.get('referencia', '')
			banco = request.data.get('banco', '')
			numero_cuenta = request.data.get('numero_cuenta', '')
			observaciones = request.data.get('observaciones', '')
			
			logger.info(f"Factura ID: {factura_id}, Monto: {monto}, Método: {metodo_pago}")
			
			# Validación básica
			if not factura_id:
				logger.error("factura_id faltante")
				return Response({
					'error': 'Se requiere factura_id'
				}, status=status.HTTP_400_BAD_REQUEST)

			if not monto:
				logger.error("monto faltante")
				return Response({
					'error': 'Se requiere el monto del pago'
				}, status=status.HTTP_400_BAD_REQUEST)
			
			# Buscar factura
			try:
				factura = Factura.objects.get(id=factura_id)
				logger.info(f"Factura encontrada: {factura.numero_factura}")
			except Factura.DoesNotExist:
				logger.error(f"Factura no encontrada con ID: {factura_id}")
				return Response({
					'error': 'Factura no encontrada'
				}, status=status.HTTP_404_NOT_FOUND)
			
			# Validar monto
			try:
				monto_decimal = Decimal(str(monto))
				logger.info(f"Monto convertido a decimal: {monto_decimal}")
				
				if monto_decimal <= 0:
					logger.error(f"Monto no válido: {monto_decimal}")
					return Response({
						'error': 'El monto debe ser mayor a 0'
					}, status=status.HTTP_400_BAD_REQUEST)
			except Exception as e:
				logger.error(f"Error al convertir monto: {e}")
				return Response({
					'error': 'El monto debe ser un número válido'
				}, status=status.HTTP_400_BAD_REQUEST)
			
			# Crear el pago
			logger.info("Preparando datos del pago...")
			pago_data = {
				'factura': factura.id,
				'fecha_pago': date.today(),
				'monto': monto_decimal,
				'metodo_pago': metodo_pago,
				'referencia': referencia,
				'banco': banco,
				'numero_cuenta': numero_cuenta,
				'observaciones': observaciones,
				'estado': 'pendiente',
			}
			
			# Si el usuario puede confirmar pagos, puede confirmar directamente
			if can_confirm_payments(request.user):
				logger.info("Usuario con permisos de confirmación - confirmando pago automáticamente")
				pago_data['estado'] = 'confirmado'

			logger.info("Validando datos con PagoSerializer...")
			pago_serializer = PagoSerializer(data=pago_data)
			
			if not pago_serializer.is_valid():
				logger.error(f"Errores de validación: {pago_serializer.errors}")
				return Response({
					'error': 'Datos de pago inválidos',
					'details': pago_serializer.errors
				}, status=status.HTTP_400_BAD_REQUEST)
			
			logger.info("Guardando pago...")
			pago = pago_serializer.save()
			logger.info(f"Pago guardado con ID: {pago.id}")

			# Si el pago está confirmado, actualizar la factura
			if pago.estado == 'confirmado':
				total_pagado = sum(p.monto for p in factura.pagos.filter(estado='confirmado'))
				nuevo_total_pagado = total_pagado
				if nuevo_total_pagado >= factura.monto_total:
					factura.estado = 'pagada'
					factura.fecha_pago = pago.fecha_pago
				factura.referencia_pago = pago.referencia or factura.referencia_pago
				factura.save()

			response_data = {
				'success': True,
				'message': 'Pago registrado exitosamente' if pago.estado == 'confirmado' else 'Pago enviado para confirmación',
				'pago': {
					'id': pago.id,
					'numero_recibo': pago.numero_recibo,
					'monto': str(pago.monto),
					'metodo_pago': pago.get_metodo_pago_display(),
					'referencia': pago.referencia,
					'estado': pago.get_estado_display(),
					'fecha_pago': pago.fecha_pago,
				}
			}

			logger.info("Pago procesado exitosamente")
			return Response(response_data, status=status.HTTP_201_CREATED)
			
		except Exception as e:
			logger.error(f"Error inesperado en pago_en_linea: {e}", exc_info=True)
			return Response({
				'error': f'Error inesperado: {str(e)}'
			}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

	@action(detail=True, methods=['patch'], permission_classes=[IsAuthenticated])
	def confirmar(self, request, pk=None):
		"""Confirmar un pago pendiente (tesorería, administradores y staff)"""
		if not can_confirm_payments(request.user):
			return Response({
				'error': 'Sin permisos para confirmar pagos. Solo tesorería, administradores y staff pueden confirmar pagos.'
			}, status=status.HTTP_403_FORBIDDEN)

		try:
			pago = self.get_object()
			
			if pago.estado != 'pendiente':
				return Response({
					'error': f'El pago está en estado {pago.estado} y no se puede confirmar'
				}, status=status.HTTP_400_BAD_REQUEST)

			# Confirmar pago
			pago.estado = 'confirmado'
			pago.procesado_por = f"{request.user.first_name} {request.user.last_name}".strip() or str(request.user)
			pago.save()

			# Actualizar factura
			factura = pago.factura
			factura.fecha_pago = pago.fecha_pago
			factura.estado = 'pagada'
			factura.referencia_pago = pago.referencia or factura.referencia_pago
			factura.save()

			return Response({
				'message': 'Pago confirmado exitosamente',
				'pago_id': pago.id,
				'estado': pago.estado,
				'factura_estado': factura.estado,
				'procesado_por': pago.procesado_por
			})

		except Exception as e:
			return Response({
				'error': f'Error confirmando pago: {str(e)}'
			}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class EstadoCuentaViewSet(viewsets.ModelViewSet):
	queryset = EstadoCuenta.objects.all().select_related('residente')
	serializer_class = EstadoCuentaSerializer
	permission_classes = [IsAuthenticated]


class CategoriaPresupuestoViewSet(viewsets.ModelViewSet):
	"""ViewSet para gestión de categorías de presupuesto"""
	queryset = CategoriaPresupuesto.objects.all()
	serializer_class = CategoriaPresupuestoSerializer
	permission_classes = [IsAuthenticated]
	filter_backends = [filters.SearchFilter, filters.OrderingFilter]
	search_fields = ['nombre', 'descripcion']
	ordering_fields = ['nombre', 'tipo']
	ordering = ['tipo', 'nombre']


class DetallePresupuestoViewSet(viewsets.ModelViewSet):
	"""ViewSet para gestión de detalles de presupuesto"""
	queryset = DetallePresupuesto.objects.all().select_related('presupuesto', 'categoria')
	serializer_class = DetallePresupuestoSerializer
	permission_classes = [IsAuthenticated]
	filter_backends = [filters.SearchFilter]
	search_fields = ['descripcion', 'categoria__nombre']


class PresupuestoViewSet(viewsets.ModelViewSet):
	"""ViewSet para gestión de presupuestos anuales"""
	queryset = Presupuesto.objects.all().prefetch_related('detalles__categoria')
	serializer_class = PresupuestoSerializer
	permission_classes = [IsAuthenticated]
	filter_backends = [filters.OrderingFilter]
	ordering_fields = ['año', 'monto_total_ingresos', 'monto_total_gastos']
	ordering = ['-año']

	@action(detail=True, methods=['post'])
	def aprobar(self, request, pk=None):
		"""Aprobar un presupuesto"""
		presupuesto = self.get_object()
		from datetime import date
		presupuesto.aprobado = True
		presupuesto.fecha_aprobacion = date.today()
		presupuesto.save()
		return Response({
			'message': f'Presupuesto {presupuesto.año} aprobado exitosamente',
			'data': self.get_serializer(presupuesto).data
		})

	@action(detail=False, methods=['get'])
	def actual(self, request):
		"""Obtener el presupuesto del año actual"""
		from datetime import date
		año_actual = date.today().year
		try:
			presupuesto = Presupuesto.objects.get(año=año_actual)
			return Response(self.get_serializer(presupuesto).data)
		except Presupuesto.DoesNotExist:
			return Response({
				'error': f'No existe presupuesto para el año {año_actual}'
			}, status=status.HTTP_404_NOT_FOUND)


class CategoriaPresupuestoViewSet(viewsets.ModelViewSet):
	queryset = CategoriaPresupuesto.objects.all().order_by('nombre')
	serializer_class = CategoriaPresupuestoSerializer
	permission_classes = [IsAuthenticated]
	filter_backends = [filters.SearchFilter, filters.OrderingFilter]
	search_fields = ['nombre', 'descripcion']
	ordering_fields = ['nombre', 'fecha_creacion']
	ordering = ['nombre']

	def get_permissions(self):
		# Solo tesorería puede crear, editar y eliminar categorías
		if self.action in ['create', 'update', 'partial_update', 'destroy']:
			if not user_in_tesoreria(self.request.user):
				return [permissions.DenyAll()]
		return super().get_permissions()


class DetallePresupuestoViewSet(viewsets.ModelViewSet):
	queryset = DetallePresupuesto.objects.all().select_related('presupuesto', 'categoria')
	serializer_class = DetallePresupuestoSerializer
	permission_classes = [IsAuthenticated]
	filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
	filterset_fields = ['presupuesto', 'categoria']
	ordering_fields = ['monto_presupuestado', 'monto_ejecutado']
	ordering = ['presupuesto', 'categoria__nombre']

	def get_permissions(self):
		# Solo tesorería puede crear, editar y eliminar detalles de presupuesto
		if self.action in ['create', 'update', 'partial_update', 'destroy']:
			if not user_in_tesoreria(self.request.user):
				return [permissions.DenyAll()]
		return super().get_permissions()

	@action(detail=True, methods=['patch'])
	def actualizar_ejecutado(self, request, pk=None):
		"""Actualizar monto ejecutado de un detalle de presupuesto"""
		if not user_in_tesoreria(request.user):
			return Response({
				'error': 'Sin permisos para actualizar presupuesto'
			}, status=status.HTTP_403_FORBIDDEN)

		try:
			detalle = self.get_object()
			monto_ejecutado = request.data.get('monto_ejecutado')

			if monto_ejecutado is None:
				return Response({
					'error': 'Se requiere monto_ejecutado'
				}, status=status.HTTP_400_BAD_REQUEST)

			# Validar que el monto sea positivo
			if float(monto_ejecutado) < 0:
				return Response({
					'error': 'El monto ejecutado debe ser positivo'
				}, status=status.HTTP_400_BAD_REQUEST)

			detalle.monto_ejecutado = monto_ejecutado
			detalle.save()

			# Recalcular totales del presupuesto padre
			presupuesto = detalle.presupuesto
			presupuesto.monto_ejecutado = sum(
				d.monto_ejecutado for d in presupuesto.detalles.all()
			)
			presupuesto.save()

			serializer = self.get_serializer(detalle)
			return Response({
				'message': 'Monto ejecutado actualizado exitosamente',
				'detalle': serializer.data,
				'presupuesto_ejecutado': presupuesto.monto_ejecutado
			})

		except Exception as e:
			return Response({
				'error': f'Error actualizando monto ejecutado: {str(e)}'
			}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)