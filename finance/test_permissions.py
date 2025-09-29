from django.test import TestCase
from django.contrib.auth.models import User, Group
from finance.permissions import user_in_tesoreria, can_confirm_payments


class PermissionsTestCase(TestCase):
    def setUp(self):
        # Crear grupos
        self.tesoreria_group = Group.objects.create(name='Tesoreria')
        self.admin_group = Group.objects.create(name='Administrador')
        
        # Crear usuarios
        self.superuser = User.objects.create_user(
            username='superuser',
            password='test123',
            is_superuser=True
        )
        
        self.staff_user = User.objects.create_user(
            username='staff',
            password='test123',
            is_staff=True
        )
        
        self.tesoreria_user = User.objects.create_user(
            username='tesoreria',
            password='test123'
        )
        self.tesoreria_user.groups.add(self.tesoreria_group)
        
        self.admin_user = User.objects.create_user(
            username='admin',
            password='test123'
        )
        self.admin_user.groups.add(self.admin_group)
        
        self.regular_user = User.objects.create_user(
            username='regular',
            password='test123'
        )

    def test_superuser_can_confirm_payments(self):
        """Los superusuarios pueden confirmar pagos"""
        self.assertTrue(can_confirm_payments(self.superuser))
        self.assertTrue(user_in_tesoreria(self.superuser))

    def test_staff_can_confirm_payments(self):
        """Los usuarios staff pueden confirmar pagos"""
        self.assertTrue(can_confirm_payments(self.staff_user))
        self.assertTrue(user_in_tesoreria(self.staff_user))

    def test_tesoreria_can_confirm_payments(self):
        """Los usuarios de tesorería pueden confirmar pagos"""
        self.assertTrue(can_confirm_payments(self.tesoreria_user))
        self.assertTrue(user_in_tesoreria(self.tesoreria_user))

    def test_admin_can_confirm_payments(self):
        """Los usuarios administradores pueden confirmar pagos"""
        self.assertTrue(can_confirm_payments(self.admin_user))

    def test_regular_user_cannot_confirm_payments(self):
        """Los usuarios regulares no pueden confirmar pagos"""
        self.assertFalse(can_confirm_payments(self.regular_user))
        self.assertFalse(user_in_tesoreria(self.regular_user))

    def test_unauthenticated_user_cannot_confirm_payments(self):
        """Los usuarios no autenticados no pueden confirmar pagos"""
        self.assertFalse(can_confirm_payments(None))
        self.assertFalse(user_in_tesoreria(None))