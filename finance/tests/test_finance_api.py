from django.test import TestCase
from rest_framework.test import APIClient
from django.urls import reverse
from accounts.models import Usuario, Residencia, Residente
from finance.models import ConceptoPago, Factura, Pago
from datetime import date, timedelta
from django.contrib.auth.models import Group


class FinanceAPITestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        # crear usuario y autenticar
        self.user = Usuario.objects.create_user(username='testuser', password='testpass', email='t@example.com')
        # crear residencia y residente
        self.residencia = Residencia.objects.create(nombre='Casa A', direccion='Calle 1', numero_unidad='A1')
        self.residente = Residente.objects.create(usuario=self.user, residencia=self.residencia)

        # login via obtain token
        resp = self.client.post('/api/auth/token/', {'username': 'testuser', 'password': 'testpass'})
        self.assertEqual(resp.status_code, 200)
        self.access = resp.data['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.access}')

        # crear un concepto
        self.concepto = ConceptoPago.objects.create(nombre='Cuota Mensual', tipo=1, monto_base=100)

    def test_create_factura_and_register_pago(self):
        # crear factura
        vencimiento = date.today() + timedelta(days=30)
        factura_data = {
            'residente': self.residente.id,
            'fecha_vencimiento': vencimiento.isoformat(),
            'subtotal': '100.00',
            'descuento': '0.00',
            'recargo': '0.00',
            'monto_total': '100.00',
            'estado': 'pendiente'
        }
        resp = self.client.post('/api/finance/facturas/', data=factura_data, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        factura_id = resp.data['id']

        # registrar pago confirmado (asignar usuario al grupo Tesoreria para confirmar)
        tes_group, _ = Group.objects.get_or_create(name='Tesoreria')
        self.user.groups.add(tes_group)
        self.user.save()
        # registrar pago
        pago_data = {
            'factura': factura_id,
            'fecha_pago': date.today().isoformat(),
            'monto': '100.00',
            'metodo_pago': 'transferencia',
            'estado': 'confirmado'
        }
        resp2 = self.client.post('/api/finance/pagos/', data=pago_data, format='json')
        self.assertEqual(resp2.status_code, 201, resp2.data)

        # comprobar que factura está marcada como pagada
        resp3 = self.client.get(f'/api/finance/facturas/{factura_id}/')
        self.assertEqual(resp3.status_code, 200)
        self.assertEqual(resp3.data['estado'], 'pagada')

    def test_create_factura_with_detalles_and_payment_permissions(self):
        # crear factura con detalles anidados
        vencimiento = date.today() + timedelta(days=30)
        detalle = {
            'concepto': self.concepto.id,
            'descripcion': 'Detalle 1',
            'cantidad': 1,
            'precio_unitario': '150.00',
            'descuento': '0.00',
            'subtotal': '150.00'
        }
        factura_data = {
            'residente': self.residente.id,
            'fecha_vencimiento': vencimiento.isoformat(),
            'descuento': '0.00',
            'recargo': '0.00',
            'estado': 'pendiente',
            'detalles': [detalle]
        }
        resp = self.client.post('/api/finance/facturas/', data=factura_data, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        factura_id = resp.data['id']
        # subtotal and monto_total should reflect detalle
        respf = self.client.get(f'/api/finance/facturas/{factura_id}/')
        self.assertEqual(respf.status_code, 200)
        self.assertEqual(str(respf.data['subtotal']), '150.00')
        self.assertEqual(str(respf.data['monto_total']), '150.00')

        # try to create a pago with estado='confirmado' as non-staff -> should be forced to pendiente
        pago_data = {
            'factura': factura_id,
            'fecha_pago': date.today().isoformat(),
            'monto': '150.00',
            'metodo_pago': 'transferencia',
            'estado': 'confirmado'
        }
        resp2 = self.client.post('/api/finance/pagos/', data=pago_data, format='json')
        self.assertEqual(resp2.status_code, 201)
        self.assertEqual(resp2.data['estado'], 'pendiente')

        # asignar usuario al grupo Tesoreria y reintentar confirmacion
        tes_group, _ = Group.objects.get_or_create(name='Tesoreria')
        self.user.groups.add(tes_group)
        self.user.save()
        resp3 = self.client.post('/api/finance/pagos/', data=pago_data, format='json')
        self.assertEqual(resp3.status_code, 201)
        self.assertEqual(resp3.data['estado'], 'confirmado')
