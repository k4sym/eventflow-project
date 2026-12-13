import io
from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone

from events.models import Event, TicketTier

from .base import ApiCase


class SeedTests(ApiCase):
    def test_counts_dates_and_overnight(self):
        self.assertEqual(Event.objects.count(), 24)  # 18 from the website + 6 added for ПР 9
        self.assertEqual(TicketTier.objects.count(), 32)
        local = lambda dt: timezone.localtime(dt).date()  # noqa: E731
        self.assertEqual(local(Event.objects.get(slug='e1').starts_at), timezone.localdate())
        self.assertEqual(local(Event.objects.get(slug='e9').starts_at), timezone.localdate() + timedelta(days=1))
        e7 = Event.objects.get(slug='e7')
        self.assertEqual(local(e7.ends_at), local(e7.starts_at) + timedelta(days=1))
        self.assertEqual(self.tier('e7').left, 0)
        self.assertEqual(e7.organizer.username, 'studio')

    def test_idempotent_and_keeps_purchases(self):
        self.client.force_authenticate(self.alice)
        base = self.tier('e9').sold
        self.client.post('/api/orders/', {'event': 'e9', 'items': [{'tier': 'a', 'qty': 3}]}, format='json')
        call_command('seed_events', stdout=io.StringIO())
        self.assertEqual(Event.objects.count(), 24)
        self.assertEqual(self.tier('e9').sold, base + 3)


class FrontendTests(ApiCase):
    seed = False

    def test_index_sets_csrf_cookie(self):
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('text/html', r['Content-Type'])
        self.assertIn('csrftoken', r.cookies)

    def test_static_files_and_traversal(self):
        self.assertEqual(self.client.get('/js/data.js').status_code, 200)
        for path in ('/js/../../backend/config/settings.py', '/js/%2e%2e/%2e%2e/backend/config/settings.py',
                     '/img/..%5c..%5cbackend%5cconfig%5csettings.py'):
            with self.subTest(path):
                r = self.client.get(path)
                self.assertIn(r.status_code, (400, 404))
                self.assertNotIn(b'SECRET_KEY', b''.join(getattr(r, 'streaming_content', [r.content])))
