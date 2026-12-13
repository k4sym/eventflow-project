from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from .base import PASSWORD, ApiCase

User = get_user_model()


class AuthTests(ApiCase):
    seed = False

    def test_register_logs_in_and_hashes_password(self):
        r = self.client.post('/api/auth/register/', {
            'username': 'aida', 'email': 'Aida@Mail.kz', 'password': PASSWORD, 'name': 'Аида',
        }, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['user']['name'], 'Аида')
        me = self.client.get('/api/auth/me/').data
        self.assertTrue(me['authenticated'])
        user = User.objects.get(username='aida')
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(user.email, 'aida@mail.kz')

    def test_register_validation(self):
        base = {'username': 'new', 'email': 'new@example.com', 'password': PASSWORD}
        for name, body in {
            'weak password': {**base, 'password': '12345'},
            'taken username': {**base, 'username': 'ALICE'},
            'taken email': {**base, 'email': 'alice@example.com'},
            'bad username': {**base, 'username': 'a b!'},
        }.items():
            with self.subTest(name):
                self.assertEqual(self.client.post('/api/auth/register/', body, format='json').status_code, 400)

    def test_login_logout(self):
        bad = self.client.post('/api/auth/login/', {'username': 'alice', 'password': 'wrong'}, format='json')
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.data['detail'], 'Неверный логин или пароль')
        ok = self.client.post('/api/auth/login/', {'username': 'alice', 'password': PASSWORD}, format='json')
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(self.client.get('/api/auth/me/').data['user']['username'], 'alice')
        self.assertEqual(self.client.post('/api/auth/logout/').status_code, 204)
        self.assertFalse(self.client.get('/api/auth/me/').data['authenticated'])


class CsrfTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient(enforce_csrf_checks=True)

    def token(self):
        self.client.get('/')
        return self.client.cookies['csrftoken'].value

    def test_login_requires_csrf(self):
        body = {'username': 'alice', 'password': PASSWORD}
        self.assertEqual(self.client.post('/api/auth/login/', body, format='json').status_code, 403)
        r = self.client.post('/api/auth/login/', body, format='json', HTTP_X_CSRFTOKEN=self.token())
        self.assertEqual(r.status_code, 200)

    def test_session_purchase_requires_csrf(self):
        self.client.post('/api/auth/login/', {'username': 'alice', 'password': PASSWORD}, format='json',
                         HTTP_X_CSRFTOKEN=self.token())
        order = {'event': 'e9', 'items': [{'tier': 'a', 'qty': 1}]}
        self.assertEqual(self.client.post('/api/orders/', order, format='json').status_code, 403)
        token = self.client.cookies['csrftoken'].value  # rotated on login
        r = self.client.post('/api/orders/', order, format='json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(r.status_code, 201, r.data)
