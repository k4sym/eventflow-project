"""Regression tests for the issues found in review."""
from datetime import timedelta

from django.utils import timezone

from events.models import Event, Order, Ticket

from .base import PASSWORD, ApiCase


class IdempotencyTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.alice)

    def order(self, **extra):
        return self.client.post('/api/orders/', {'event': 'e9', 'items': [{'tier': 'a', 'qty': 2}], **extra}, format='json')

    def test_retry_with_same_key_returns_first_order(self):
        before = self.tier('e9').sold
        first = self.order(idempotency_key='checkout-1234-abcd')
        again = self.order(idempotency_key='checkout-1234-abcd')
        self.assertEqual(first.status_code, 201)
        self.assertEqual(again.status_code, 200)
        self.assertEqual(first.data['order']['id'], again.data['order']['id'])
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Ticket.objects.count(), 2)
        self.assertEqual(self.tier('e9').sold, before + 2)

    def test_key_is_per_user(self):
        self.order(idempotency_key='shared-key-0001')
        self.client.force_authenticate(self.bob)
        r = self.order(idempotency_key='shared-key-0001')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Order.objects.count(), 2)

    def test_bad_key_rejected(self):
        self.assertEqual(self.order(idempotency_key='short').status_code, 400)

    def test_price_changed(self):
        r = self.order(expected_total=1000)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.data['code'], 'price_changed')
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.order(expected_total=14000).status_code, 201)


class ThrottleTests(ApiCase):
    seed = False

    def test_forwarded_for_does_not_reset_login_limit(self):
        codes = [
            self.client.post('/api/auth/login/', {'username': 'alice', 'password': 'wrong'}, format='json',
                             HTTP_X_FORWARDED_FOR=f'10.0.0.{i}').status_code
            for i in range(25)
        ]
        self.assertIn(429, codes)


class LoginCaseTests(ApiCase):
    seed = False

    def test_login_ignores_username_case(self):
        r = self.client.post('/api/auth/login/', {'username': 'ALICE', 'password': PASSWORD}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['user']['username'], 'alice')


class ListWindowTests(ApiCase):
    def test_today_finished_events_stay_and_ids_fetch_past(self):
        now = timezone.now()
        Event.objects.filter(slug='e8').update(starts_at=now - timedelta(minutes=10), ends_at=now - timedelta(minutes=5))
        old = self.make_event(days=-5, slug='old')
        got = [e['id'] for e in self.client.get('/api/events/', {'page_size': 100}).data['results']]
        if timezone.localtime(now - timedelta(minutes=10)).date() == timezone.localdate():
            self.assertIn('e8', got)
        self.assertNotIn(old.slug, got)
        r = self.client.get('/api/events/', {'ids': 'old,e1'})
        self.assertEqual({e['id'] for e in r.data['results']}, {'old', 'e1'})


class EventInputTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.alice)

    def body(self, **over):
        data = {
            'title': 'Вечер', 'cat': 'music', 'date': (timezone.localdate() + timedelta(days=2)).isoformat(),
            'start': '19:00', 'end': '21:00', 'venue': 'Зал', 'tiers': [{'name': 'A', 'price': 0, 'total': 5}],
        }
        data.update(over)
        return data

    def test_control_characters_stripped(self):
        r = self.client.post('/api/events/', self.body(title='Вечер\r\nBEGIN:VEVENT'), format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertNotIn('\n', r.data['title'])
        self.assertNotIn('\r', r.data['title'])

    def test_seconds_rejected(self):
        self.assertEqual(self.client.post('/api/events/', self.body(start='19:00:59'), format='json').status_code, 400)

    def test_new_tier_never_reuses_a_deleted_code(self):
        ev = self.make_event(organizer=self.alice)
        url = f'/api/events/{ev.slug}/'
        r = self.client.patch(url, {'tiers': [{'id': 'a', 'name': 'Стандарт', 'price': 1000, 'total': 5},
                                              {'name': 'VIP', 'price': 5000, 'total': 2}]}, format='json')
        vip = r.data['tiers'][1]['id']
        self.client.patch(url, {'tiers': [{'id': 'a', 'name': 'Стандарт', 'price': 1000, 'total': 5}]}, format='json')
        r = self.client.patch(url, {'tiers': [{'id': 'a', 'name': 'Стандарт', 'price': 1000, 'total': 5},
                                              {'name': 'VIP 2', 'price': 9000, 'total': 2}]}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertNotEqual(r.data['tiers'][1]['id'], vip)
