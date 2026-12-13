import re
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from events.models import Order, Ticket, TicketTier

from .base import ApiCase

URL = '/api/orders/'


class PurchaseTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.alice)

    def buy(self, event, items, **extra):
        return self.client.post(URL, {'event': event, 'items': items, **extra}, format='json')

    def test_purchase_decrements_left_and_uses_server_price(self):
        before = self.tier('e9').sold
        r = self.buy('e9', [{'tier': 'a', 'qty': 2, 'price': 1, 'total': 1}])
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(self.tier('e9').sold, before + 2)
        self.assertEqual(len(r.data['tickets']), 2)
        self.assertEqual(r.data['order']['total'], 14000)
        self.assertEqual(Order.objects.get().total, 14000)
        codes = [t['code'] for t in r.data['tickets']]
        self.assertEqual(len(set(codes)), 2)
        for c in codes:
            self.assertRegex(c, r'^EF-[A-Z2-9]{4}-\d{2}$')
        ev_tier = r.data['event']['tiers'][0]
        self.assertEqual(ev_tier['left'], ev_tier['total'] - ev_tier['sold'])
        # Defaults the holder to the account
        self.assertEqual(r.data['tickets'][0]['holder'], 'Алиса')
        self.assertEqual(r.data['tickets'][0]['eventId'], 'e9')

    def test_overbooking_rejected_and_nothing_written(self):
        ev = self.make_event(capacity=5, sold=4)
        r = self.buy(ev.slug, [{'tier': 'a', 'qty': 2}])
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.data['code'], 'sold_out')
        self.assertEqual(r.data['left'], 1)
        self.assertEqual(self.tier(ev.slug).sold, 4)
        self.assertFalse(Order.objects.exists())
        self.assertFalse(Ticket.objects.exists())

    def test_sold_out_seed_tier(self):
        r = self.buy('e7', [{'tier': 'a', 'qty': 1}])
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.data['left'], 0)

    def test_second_item_failure_rolls_back_first(self):
        ev = self.make_event(capacity=10, sold=0)
        TicketTier.objects.create(event=ev, code='b', name='VIP', price=5000, capacity=2, sold=2)
        r = self.buy(ev.slug, [{'tier': 'a', 'qty': 3}, {'tier': 'b', 'qty': 1}])
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.tier(ev.slug, 'a').sold, 0)
        self.assertFalse(Ticket.objects.exists())

    def test_exact_remaining_seats(self):
        ev = self.make_event(capacity=5, sold=3)
        r = self.buy(ev.slug, [{'tier': 'a', 'qty': 2}])
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['event']['tiers'][0]['left'], 0)

    def test_invalid_quantities(self):
        for qty in (0, -1, 11, 'abc', 2.5, True, None):
            with self.subTest(qty=qty):
                r = self.buy('e9', [{'tier': 'a', 'qty': qty}])
                self.assertEqual(r.status_code, 400)

    def test_invalid_items(self):
        other = self.make_event()
        cases = {
            'empty': [],
            'duplicate': [{'tier': 'a', 'qty': 1}, {'tier': 'a', 'qty': 1}],
            'unknown tier': [{'tier': 'zz', 'qty': 1}],
            'too many in total': [{'tier': 'a', 'qty': 6}, {'tier': 'b', 'qty': 5}],
        }
        for name, items in cases.items():
            with self.subTest(name):
                self.assertEqual(self.buy('e9', items).status_code, 400)
        # A tier code that exists only on another event is unknown here
        TicketTier.objects.filter(event=other).update(code='q')
        self.assertEqual(self.buy('e12', [{'tier': 'q', 'qty': 1}]).status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_unknown_event_404(self):
        self.assertEqual(self.buy('nope', [{'tier': 'a', 'qty': 1}]).status_code, 404)

    def test_anonymous_forbidden(self):
        self.client.force_authenticate(None)
        r = self.buy('e9', [{'tier': 'a', 'qty': 1}])
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.data['code'], 'not_authenticated')

    def test_free_event(self):
        r = self.buy('e12', [{'tier': 'a', 'qty': 1}])
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['order']['total'], 0)

    def test_ended_event(self):
        ev = self.make_event(days=-2)
        r = self.buy(ev.slug, [{'tier': 'a', 'qty': 1}])
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.data['code'], 'event_ended')

    def test_holder_validated(self):
        r = self.buy('e9', [{'tier': 'a', 'qty': 1}], holder={'name': 'Аида', 'email': 'not-an-email'})
        self.assertEqual(r.status_code, 400)
        r = self.buy('e9', [{'tier': 'a', 'qty': 1}], holder={'name': 'Аида', 'email': 'a@mail.kz'})
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['tickets'][0]['email'], 'a@mail.kz')

    def test_db_constraint_blocks_oversell(self):
        tier = self.tier('e9')
        with self.assertRaises(IntegrityError), transaction.atomic():
            TicketTier.objects.filter(pk=tier.pk).update(sold=F('capacity') + 1)


class MyTicketsTests(ApiCase):
    def test_anonymous_forbidden(self):
        self.assertEqual(self.client.get('/api/tickets/').status_code, 401)

    def test_only_own_tickets(self):
        self.client.force_authenticate(self.alice)
        self.client.post(URL, {'event': 'e9', 'items': [{'tier': 'a', 'qty': 2}]}, format='json')
        self.assertEqual(len(self.client.get('/api/tickets/').data), 2)
        self.client.force_authenticate(self.bob)
        self.assertEqual(self.client.get('/api/tickets/').data, [])
