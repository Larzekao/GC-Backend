from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.core import mail
from rest_framework.test import APIClient
from datetime import timedelta

from django.contrib.auth import get_user_model
from .. import models

Usuario = get_user_model()


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class AuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = Usuario.objects.create_user(
            username='testuser',
            email='testuser@example.com',
            password='old_password123'
        )

    def test_password_reset_request_and_confirm(self):
        # Request password reset
        url = reverse('password_reset_request')
        resp = self.client.post(url, {'email': 'testuser@example.com'}, format='json')
        self.assertEqual(resp.status_code, 200)
        # Check token created
        tokens = models.PasswordResetToken.objects.filter(user=self.user)
        self.assertTrue(tokens.exists())
        token = tokens.first()
        self.assertFalse(token.used)

        # Check email sent
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(token.token, mail.outbox[0].body)

        # Confirm reset with new password
        url_confirm = reverse('password_reset_confirm')
        resp2 = self.client.post(url_confirm, {
            'token': token.token,
            'password': 'new_secure_password1',
            'password_confirm': 'new_secure_password1'
        }, format='json')
        self.assertEqual(resp2.status_code, 200)

        # Refresh token object
        token.refresh_from_db()
        self.user.refresh_from_db()
        self.assertTrue(token.used)
        self.assertTrue(self.user.check_password('new_secure_password1'))

    def test_logout_blacklists_refresh(self):
        # Obtain tokens via JWT endpoint
        url_token = reverse('token_obtain_pair')
        resp = self.client.post(url_token, {'username': 'testuser', 'password': 'old_password123'}, format='json')
        # Debug: print response if not 200
        if resp.status_code != 200:
            print('TOKEN RESP:', resp.status_code, getattr(resp, 'data', None))
        self.assertEqual(resp.status_code, 200)
        access = resp.data.get('access')
        refresh = resp.data.get('refresh')
        self.assertIsNotNone(access)
        self.assertIsNotNone(refresh)

        # Logout single device by blacklisting refresh
        url_logout = reverse('token_logout')
        # Authenticate with access token
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        resp2 = self.client.post(url_logout, {'refresh': refresh}, format='json')
        if resp2.status_code != 200:
            print('LOGOUT RESP:', resp2.status_code, getattr(resp2, 'data', None))
        self.assertEqual(resp2.status_code, 200)

        # Try to refresh the access token using the blacklisted refresh token
        url_refresh = reverse('token_refresh')
        resp3 = self.client.post(url_refresh, {'refresh': refresh}, format='json')
        # After blacklisting, refresh should fail (401 or 400 depending on SimpleJWT)
        self.assertNotEqual(resp3.status_code, 200)


