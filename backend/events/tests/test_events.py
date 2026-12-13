from datetime import datetime, timedelta
from unittest import mock

from django.utils import timezone

from events.models import Event, Ticket

from .base import ApiCase

URL = '/api/events/'


def ids(resp):
    return [e['id'] for e in resp.data['results']]


def rows(resp):
    return resp.data['results']


class EventListTests(ApiCase):
    def test_public_list_matches_frontend_shape(self):
        r = self.client.get(URL, {'page_size': 100})
        self.assertEqual(r.status_code, 200)
        e1 = next(e for e in rows(r) if e['id'] == 'e1')
        for key in ('id', 'cat', 'date', 'start', 'end', 'title', 'venue', 'organizer', 'mine', 'desc', 'tiers', 'photo'):
            self.assertIn(key, e1)
        self.assertEqual(e1['date'], timezone.localdate().isoformat())
        self.assertEqual((e1['start'], e1['end']), ('20:00', '23:00'))
        self.assertEqual(len(e1['desc']), 2)
        self.assertEqual(set(e1['tiers'][0]), {'id', 'name', 'price', 'total', 'sold', 'left'})
        self.assertFalse(e1['mine'])

    def test_search_is_case_insensitive_for_cyrillic(self):
        self.assertIn('e1', ids(self.client.get(URL, {'page_size': 100, 'q': 'ДЖАЗ', 'include_past': 1})))
        self.assertIn('e2', ids(self.client.get(URL, {'page_size': 100, 'q': 'абай', 'include_past': 1})))  # venue
        self.assertIn('e4', ids(self.client.get(URL, {'page_size': 100, 'q': 'run club', 'include_past': 1})))  # organizer

    def test_category_filter(self):
        r = self.client.get(URL, {'page_size': 100, 'cat': 'music,art', 'include_past': 1})
        self.assertTrue(rows(r))
        self.assertTrue(all(e['cat'] in ('music', 'art') for e in rows(r)))

    def test_free_filter(self):
        got = ids(self.client.get(URL, {'page_size': 100, 'free': 1, 'include_past': 1}))
        self.assertIn('e2', got)
        self.assertNotIn('e1', got)

    def test_when_tomorrow(self):
        got = ids(self.client.get(URL, {'page_size': 100, 'when': 'd1'}))
        self.assertEqual(set(got), {'e9', 'e10', 'e11', 'e12'})

    def test_weekend(self):
        # Pretend today is a Wednesday: Saturday and Sunday are d3 and d4.
        wed = timezone.make_aware(datetime(2026, 12, 9, 9, 0))
        shift = timezone.localdate(wed) - timezone.localdate()  # re-anchor the seed to that Wednesday
        for ev in Event.objects.all():
            Event.objects.filter(pk=ev.pk).update(starts_at=ev.starts_at + shift, ends_at=ev.ends_at + shift)
        with mock.patch('django.utils.timezone.now', return_value=wed):
            got = ids(self.client.get(URL, {'page_size': 100, 'when': 'weekend'}))
        self.assertEqual(set(got), {'e15', 'e16', 'e20', 'e21'})

    def test_sorts(self):
        prices = [min(t['price'] for t in e['tiers']) for e in self.client.get(URL, {'page_size': 100, 'sort': 'price', 'include_past': 1}).data['results']]
        self.assertEqual(prices, sorted(prices))
        sold = [sum(t['sold'] for t in e['tiers']) for e in self.client.get(URL, {'page_size': 100, 'sort': 'popular', 'include_past': 1}).data['results']]
        self.assertEqual(sold, sorted(sold, reverse=True))
        self.assertEqual(self.client.get(URL, {'page_size': 100, 'sort': 'nope'}).status_code, 400)
        self.assertEqual(self.client.get(URL, {'page_size': 100, 'when': 'someday'}).status_code, 400)

    def test_past_hidden_by_default(self):
        past = self.make_event(days=-3, slug='past')
        self.assertNotIn(past.slug, ids(self.client.get(URL, {'page_size': 100})))
        self.assertIn(past.slug, ids(self.client.get(URL, {'page_size': 100, 'include_past': 1})))
        self.assertEqual(self.client.get(f'{URL}past/').status_code, 200)

    def test_detail_404(self):
        self.assertEqual(self.client.get(f'{URL}nope/').status_code, 404)

    def test_mine_flag(self):
        self.client.force_authenticate(self.alice)
        ev = self.make_event(organizer=self.alice)
        r = self.client.get(URL, {'page_size': 100, 'mine': 1})
        self.assertEqual(ids(r), [ev.slug])
        self.assertTrue(rows(r)[0]['mine'])


def new_event(**over):
    day = (timezone.localdate() + timedelta(days=3)).isoformat()
    data = {
        'title': 'Мой концерт', 'cat': 'music', 'date': day, 'start': '19:00', 'end': '22:00',
        'venue': 'Клуб', 'address': 'ул. Абая, 1', 'desc': ['Первый абзац', 'Второй'],
        'tiers': [{'name': 'Танцпол', 'price': 5000, 'total': 100}],
    }
    data.update(over)
    return data


class EventWriteTests(ApiCase):
    def test_anonymous_cannot_create(self):
        self.assertEqual(self.client.post(URL, new_event(), format='json').status_code, 401)

    def test_create_ignores_client_owned_fields(self):
        self.client.force_authenticate(self.alice)
        body = new_event(id='e1', organizer='Кто-то', mine=False, photo='http://evil/x.jpg')
        body['tiers'][0]['sold'] = 500
        r = self.client.post(URL, body, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertNotEqual(r.data['id'], 'e1')
        self.assertTrue(r.data['mine'])
        self.assertEqual(r.data['organizer'], 'Алиса')
        self.assertIsNone(r.data['photo'])
        self.assertEqual(r.data['tiers'][0]['sold'], 0)
        self.assertEqual(Event.objects.get(slug=r.data['id']).organizer, self.alice)

    def test_overnight_event(self):
        self.client.force_authenticate(self.alice)
        r = self.client.post(URL, new_event(start='23:00', end='03:30'), format='json')
        self.assertEqual(r.status_code, 201, r.data)
        ev = Event.objects.get(slug=r.data['id'])
        self.assertEqual(ev.ends_at - ev.starts_at, timedelta(hours=4, minutes=30))

    def test_create_validation(self):
        self.client.force_authenticate(self.alice)
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        tier = {'name': 'A', 'price': 0, 'total': 1}
        cases = {
            'same start and end': new_event(end='19:00'),
            'past date': new_event(date=yesterday),
            'long title': new_event(title='x' * 91),
            'no tiers': new_event(tiers=[]),
            'eleven tiers': new_event(tiers=[{**tier, 'name': f'T{i}'} for i in range(11)]),
            'zero capacity': new_event(tiers=[{**tier, 'total': 0}]),
            'negative price': new_event(tiers=[{**tier, 'price': -1}]),
            'unknown category': new_event(cat='opera'),
            'duplicate tier names': new_event(tiers=[tier, tier]),
        }
        for name, body in cases.items():
            with self.subTest(name):
                self.assertEqual(self.client.post(URL, body, format='json').status_code, 400)

    def test_only_organizer_can_edit_or_delete(self):
        ev = self.make_event(organizer=self.alice)
        self.client.force_authenticate(self.bob)
        self.assertEqual(self.client.patch(f'{URL}{ev.slug}/', {'title': 'Чужое'}, format='json').status_code, 403)
        self.assertEqual(self.client.delete(f'{URL}{ev.slug}/').status_code, 403)
        # Seed events without an organizer are nobody's to change
        self.assertEqual(self.client.patch(f'{URL}e1/', {'title': 'x'}, format='json').status_code, 403)

        self.client.force_authenticate(self.alice)
        r = self.client.patch(f'{URL}{ev.slug}/', {'title': 'Новое название'}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['title'], 'Новое название')
        self.assertIn('новое', Event.objects.get(pk=ev.pk).search_text)

    def test_capacity_cannot_drop_below_sold(self):
        ev = self.make_event(organizer=self.alice, capacity=10, sold=6)
        self.client.force_authenticate(self.alice)
        r = self.client.patch(f'{URL}{ev.slug}/', {'tiers': [{'id': 'a', 'name': 'Стандарт', 'price': 1000, 'total': 5}]}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.tier(ev.slug).capacity, 10)
        r = self.client.patch(f'{URL}{ev.slug}/', {'tiers': [
            {'id': 'a', 'name': 'Стандарт', 'price': 1000, 'total': 6},
            {'name': 'VIP', 'price': 9000, 'total': 4},
        ]}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual([t['total'] for t in r.data['tiers']], [6, 4])

    def test_cannot_remove_tier_with_sales(self):
        ev = self.make_event(organizer=self.alice, sold=1)
        self.client.force_authenticate(self.alice)
        r = self.client.patch(f'{URL}{ev.slug}/', {'tiers': [{'name': 'Другой', 'price': 0, 'total': 5}]}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_delete(self):
        self.client.force_authenticate(self.alice)
        empty = self.make_event(organizer=self.alice)
        self.assertEqual(self.client.delete(f'{URL}{empty.slug}/').status_code, 204)
        sold = self.make_event(organizer=self.alice)
        self.client.post('/api/orders/', {'event': sold.slug, 'items': [{'tier': 'a', 'qty': 1}]}, format='json')
        self.assertEqual(self.client.delete(f'{URL}{sold.slug}/').status_code, 409)
        self.assertTrue(Ticket.objects.exists())
