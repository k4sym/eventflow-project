"""Tests for the course requirements: PUT (ПР 6), related routes (ПР 8), lists (ПР 9), JWT (ПР 11),
roles (ПР 12), one error format (ПР 13) and configuration from the environment (ПР 14)."""
import io
from datetime import timedelta
from pathlib import Path

from django.contrib.auth.models import Group
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from config.env import database_config, env_bool, env_list
from events.models import Category, Event
from events.roles import ORGANIZERS, VISITORS, role_of

from .base import PASSWORD, ApiCase, User

EVENTS = '/api/events/'


def event_body(**over):
    data = {
        'title': 'Вечер', 'cat': 'music', 'date': (timezone.localdate() + timedelta(days=3)).isoformat(),
        'start': '19:00', 'end': '21:00', 'venue': 'Зал', 'address': 'ул. Абая, 1', 'desc': ['Текст'],
        'tiers': [{'name': 'Стандарт', 'price': 1000, 'total': 10}],
    }
    data.update(over)
    return data


# ---------------------------------------------------------------- ПР 14
class ConfigTests(SimpleTestCase):
    base = Path('/app')

    def test_sqlite_by_default(self):
        db = database_config({}, self.base)
        self.assertEqual(db['ENGINE'], 'django.db.backends.sqlite3')
        self.assertEqual(db['OPTIONS']['transaction_mode'], 'IMMEDIATE')

    def test_postgres_from_parts_has_no_sqlite_options(self):
        db = database_config({'DB_ENGINE': 'postgresql', 'DB_NAME': 'eventflow', 'DB_USER': 'ef',
                              'DB_PASSWORD': 'pw', 'DB_HOST': 'db', 'DB_PORT': '5432'}, self.base)
        self.assertEqual(db['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual((db['NAME'], db['USER'], db['HOST'], db['PORT']), ('eventflow', 'ef', 'db', '5432'))
        self.assertNotIn('OPTIONS', db)

    def test_database_url(self):
        db = database_config({'DATABASE_URL': 'postgres://ef:p%40ss@localhost:6543/efdb'}, self.base)
        self.assertEqual((db['NAME'], db['USER'], db['PASSWORD'], db['PORT']), ('efdb', 'ef', 'p@ss', '6543'))

    def test_bad_config(self):
        with self.assertRaises(ImproperlyConfigured):
            database_config({'DB_ENGINE': 'oracle'}, self.base)
        with self.assertRaises(ImproperlyConfigured):
            database_config({'DB_ENGINE': 'postgresql'}, self.base)  # no DB_NAME
        with self.assertRaises(ImproperlyConfigured):
            env_bool({'X': 'maybe'}, 'X', False)

    def test_helpers(self):
        self.assertTrue(env_bool({'X': 'Yes'}, 'X', False))
        self.assertFalse(env_bool({'X': '0'}, 'X', True))
        self.assertTrue(env_bool({}, 'X', True))
        self.assertEqual(env_list({'H': 'a.kz, b.kz,,'}, 'H'), ['a.kz', 'b.kz'])


# ---------------------------------------------------------------- ПР 11
class JwtTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient(enforce_csrf_checks=True)

    def tokens(self, username='alice', password=PASSWORD):
        return self.client.post('/api/token/', {'username': username, 'password': password}, format='json')

    def bearer(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    def test_obtain_and_use_token(self):
        r = self.tokens()
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.data)
        self.assertIn('refresh', r.data)
        self.assertEqual(r.data['user']['role'], 'organizer')
        self.bearer(r.data['access'])
        me = self.client.get('/api/profile/')
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data['username'], 'alice')
        self.assertIn(ORGANIZERS, me.data['groups'])

    def test_username_case_ignored(self):
        self.assertEqual(self.tokens('ALICE').status_code, 200)

    def test_wrong_password_401(self):
        r = self.tokens(password='nope')
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.data['status'], 401)

    def test_no_token_401_with_challenge(self):
        r = self.client.get('/api/profile/')
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.data['code'], 'not_authenticated')
        self.assertIn('Bearer', r['WWW-Authenticate'])

    def test_invalid_and_expired_token_401(self):
        self.bearer('garbage.token.value')
        r = self.client.get('/api/profile/')
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.data['code'], 'token_not_valid')
        self.assertIsInstance(r.data['detail'], str)
        expired = AccessToken.for_user(self.alice)
        expired.set_exp(lifetime=-timedelta(minutes=1))
        self.bearer(str(expired))
        self.assertEqual(self.client.get('/api/profile/').status_code, 401)

    def test_refresh_and_verify(self):
        r = self.tokens()
        refreshed = self.client.post('/api/token/refresh/', {'refresh': r.data['refresh']}, format='json')
        self.assertEqual(refreshed.status_code, 200)
        self.assertIn('access', refreshed.data)
        self.assertEqual(self.client.post('/api/token/verify/', {'token': r.data['access']}, format='json').status_code, 200)
        self.assertEqual(self.client.post('/api/token/verify/', {'token': 'junk'}, format='json').status_code, 401)

    def test_jwt_writes_need_no_csrf(self):
        self.bearer(self.tokens().data['access'])
        self.assertEqual(self.client.post(EVENTS, event_body(), format='json').status_code, 201)

    def test_write_without_token_401(self):
        self.assertEqual(self.client.post(EVENTS, event_body(), format='json').status_code, 401)


# ---------------------------------------------------------------- ПР 12
class RoleTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.staff = User.objects.create_user('boss', 'boss@example.com', PASSWORD, is_staff=True)

    def test_visitor_cannot_publish_organizer_can(self):
        self.client.force_authenticate(self.bob)
        r = self.client.post(EVENTS, event_body(), format='json')
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.data['code'], 'permission_denied')
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.post(EVENTS, event_body(), format='json').status_code, 201)

    def test_visitor_can_buy(self):
        self.client.force_authenticate(self.bob)
        r = self.client.post('/api/orders/', {'event': 'e9', 'items': [{'tier': 'a', 'qty': 1}]}, format='json')
        self.assertEqual(r.status_code, 201)

    def test_organizer_cannot_touch_foreign_events(self):
        other = User.objects.create_user('carol', 'carol@example.com', PASSWORD)
        ev = self.make_event(organizer=other)
        self.client.force_authenticate(self.alice)
        url = f'{EVENTS}{ev.slug}/'
        self.assertEqual(self.client.patch(url, {'title': 'x'}, format='json').status_code, 403)
        self.assertEqual(self.client.put(url, event_body(), format='json').status_code, 403)
        self.assertEqual(self.client.delete(url).status_code, 403)

    def test_staff_can_change_any_event(self):
        ev = self.make_event(organizer=self.alice)
        self.client.force_authenticate(self.staff)
        url = f'{EVENTS}{ev.slug}/'
        self.assertEqual(self.client.patch(url, {'title': 'Проверено'}, format='json').status_code, 200)
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_only_staff_writes_categories(self):
        body = {'id': 'kids', 'name': 'Детям', 'color': '#22AA55', 'soft': '#CCEEDD', 'lead': ''}
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.post('/api/categories/', body, format='json').status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post('/api/categories/', body, format='json').status_code, 401)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.post('/api/categories/', body, format='json').status_code, 201)

    def test_register_roles(self):
        def register(name, **extra):
            return self.client.post('/api/auth/register/', {'username': name, 'email': f'{name}@example.com',
                                                            'password': PASSWORD, **extra}, format='json')
        r = register('newvisitor')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['user']['role'], 'visitor')
        self.client.logout()
        r = register('neworg', role='organizer')
        self.assertEqual(r.data['user']['role'], 'organizer')
        self.assertTrue(User.objects.get(username='neworg').groups.filter(name=ORGANIZERS).exists())
        self.client.logout()
        self.assertEqual(register('sneaky', role='admin').status_code, 400)

    def test_seed_users_and_roles(self):
        self.assertTrue(Group.objects.filter(name=ORGANIZERS).exists())
        self.assertTrue(Group.objects.filter(name=VISITORS).exists())
        roles = {u.username: role_of(u) for u in User.objects.filter(username__in=['admin', 'studio', 'org2', 'anna', 'timur'])}
        self.assertEqual(roles, {'admin': 'admin', 'studio': 'organizer', 'org2': 'organizer',
                                 'anna': 'visitor', 'timur': 'visitor'})
        anna = User.objects.get(username='anna')
        anna.set_password('Changed-pass-77')
        anna.save()
        call_command('seed_events', stdout=io.StringIO())
        anna.refresh_from_db()
        self.assertTrue(anna.check_password('Changed-pass-77'))  # re-seeding never resets a password


# ---------------------------------------------------------------- ПР 6
class PutTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.alice)
        self.ev = self.make_event(organizer=self.alice)
        self.url = f'{EVENTS}{self.ev.slug}/'

    def test_put_replaces_event(self):
        r = self.client.put(self.url, event_body(title='Новое', address='', desc=[],
                                                 tiers=[{'id': 'a', 'name': 'Стандарт', 'price': 2000, 'total': 8}]),
                            format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['title'], 'Новое')
        self.assertEqual(r.data['desc'], [])
        self.assertEqual(r.data['tiers'][0]['price'], 2000)

    def test_put_requires_every_field(self):
        body = event_body()
        del body['venue']
        r = self.client.put(self.url, body, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('venue', r.data['errors'])

    def test_put_cannot_drop_a_sold_tier(self):
        self.client.post('/api/orders/', {'event': self.ev.slug, 'items': [{'tier': 'a', 'qty': 1}]}, format='json')
        r = self.client.put(self.url, event_body(tiers=[{'name': 'Другой', 'price': 0, 'total': 5}]), format='json')
        self.assertEqual(r.status_code, 400)

    def test_put_unknown_404(self):
        r = self.client.put(f'{EVENTS}nope/', event_body(), format='json')
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.data['code'], 'not_found')

    def test_past_event_still_reachable(self):
        past = self.make_event(organizer=self.alice, days=-3, slug='gone')
        self.assertEqual(self.client.get(f'{EVENTS}gone/').status_code, 200)
        self.assertEqual(self.client.patch(f'{EVENTS}gone/', {'venue': 'Другой зал'}, format='json').status_code, 200)
        self.assertTrue(Event.objects.filter(pk=past.pk, venue='Другой зал').exists())


# ---------------------------------------------------------------- ПР 8
class RelatedTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.staff = User.objects.create_user('boss', 'boss@example.com', PASSWORD, is_staff=True)

    def test_category_crud_and_validation(self):
        self.client.force_authenticate(self.staff)
        body = {'id': 'kids', 'name': 'Детям', 'color': '#22AA55', 'soft': '#CCEEDD', 'lead': 'Для всей семьи'}
        self.assertEqual(self.client.post('/api/categories/', body, format='json').status_code, 201)
        dup = self.client.post('/api/categories/', body, format='json')
        self.assertEqual(dup.status_code, 400)
        self.assertIn('id', dup.data['errors'])
        self.assertEqual(self.client.post('/api/categories/', {**body, 'id': 'x2', 'color': 'red'}, format='json').status_code, 400)
        self.assertEqual(self.client.put('/api/categories/kids/', {**body, 'id': 'children'}, format='json').status_code, 400)
        self.assertEqual(self.client.patch('/api/categories/kids/', {'name': 'Детские'}, format='json').status_code, 200)
        self.assertEqual(self.client.delete('/api/categories/kids/').status_code, 204)
        busy = self.client.delete('/api/categories/music/')
        self.assertEqual(busy.status_code, 409)
        self.assertEqual(busy.data['code'], 'protected')

    def test_rename_category_updates_search(self):
        self.client.force_authenticate(self.staff)
        self.client.patch('/api/categories/tech/', {'name': 'Технологии'}, format='json')
        r = self.client.get(EVENTS, {'search': 'технологии', 'include_past': 1, 'page_size': 100})
        self.assertTrue(r.data['results'])
        self.assertTrue(all(e['cat'] == 'tech' for e in r.data['results']))

    def test_events_of_category(self):
        r = self.client.get('/api/categories/music/events/', {'include_past': 1})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data['results']), 5)  # one page
        self.assertGreater(r.data['count'], 5)
        self.assertTrue(all(e['cat'] == 'music' for e in r.data['results']))
        self.assertEqual(self.client.get('/api/categories/nope/events/').status_code, 404)

    def test_tiers_of_event(self):
        r = self.client.get(f'{EVENTS}e18/tiers/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual([t['id'] for t in r.data], ['a', 'b', 'c'])
        self.assertEqual(self.client.get(f'{EVENTS}nope/tiers/').status_code, 404)

    def test_nested_category_and_bad_reference(self):
        e = self.client.get(f'{EVENTS}e1/').data
        self.assertEqual(e['category'], {'id': 'music', 'name': 'Музыка', 'color': '#6C4DF5'})
        self.client.force_authenticate(self.alice)
        r = self.client.post(EVENTS, event_body(cat='opera'), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('cat', r.data['errors'])

    def test_categories_list_is_plain(self):
        r = self.client.get('/api/categories/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.data), Category.objects.count())


# ---------------------------------------------------------------- ПР 9
class ListingTests(ApiCase):
    def test_five_per_page(self):
        r = self.client.get(EVENTS, {'include_past': 1})
        self.assertEqual(r.data['count'], 24)
        self.assertEqual(len(r.data['results']), 5)
        self.assertIsNotNone(r.data['next'])
        self.assertEqual(len(self.client.get(EVENTS, {'include_past': 1, 'page_size': 1000}).data['results']), 24)
        self.assertEqual(self.client.get(EVENTS, {'page': 999}).status_code, 404)

    def test_pages_do_not_overlap(self):
        seen, page = [], 1
        while True:
            r = self.client.get(EVENTS, {'include_past': 1, 'page': page, 'ordering': 'min_price'})
            seen += [e['id'] for e in r.data['results']]
            if not r.data['next']:
                break
            page += 1
        self.assertEqual(len(seen), 24)
        self.assertEqual(len(set(seen)), 24)

    def test_ordering(self):
        def order(value):
            return self.client.get(EVENTS, {'include_past': 1, 'page_size': 100, 'ordering': value}).data['results']
        starts = [e['starts_at'] for e in order('-starts_at')]
        self.assertEqual(starts, sorted(starts, reverse=True))
        prices = [e['min_price'] for e in order('min_price')]
        self.assertEqual(prices, sorted(prices))
        titles = [e['title'] for e in order('title')]
        self.assertEqual(titles, sorted(titles))

    def test_combined_filters(self):
        day = timezone.localdate() + timedelta(days=1)
        r = self.client.get(EVENTS, {'search': 'ФЕСТИВАЛЬ', 'cat': 'food', 'date_from': day.isoformat(),
                                     'date_to': day.isoformat(), 'ordering': '-starts_at'})
        self.assertEqual([e['id'] for e in r.data['results']], ['e12'])

    def test_price_range(self):
        r = self.client.get(EVENTS, {'price_min': 10000, 'price_max': 20000, 'include_past': 1, 'page_size': 100})
        self.assertTrue(r.data['results'])
        self.assertTrue(all(10000 <= e['min_price'] <= 20000 for e in r.data['results']))

    def test_bad_values(self):
        r = self.client.get(EVENTS, {'date_from': 'yesterday'})
        self.assertEqual(r.status_code, 400)
        self.assertIn('date_from', r.data['errors'])
        self.assertIn('sort', self.client.get(EVENTS, {'sort': 'nope'}).data['errors'])

    def test_old_aliases(self):
        r = self.client.get(EVENTS, {'q': 'джаз', 'sort': 'price', 'include_past': 1, 'page_size': 100})
        self.assertIn('e1', [e['id'] for e in r.data['results']])

    def test_organizer_filter(self):
        r = self.client.get(EVENTS, {'organizer': 'org2', 'page_size': 100})
        self.assertEqual({e['id'] for e in r.data['results']}, {'e19', 'e20', 'e21', 'e22', 'e23', 'e24'})


# ---------------------------------------------------------------- ПР 13
class ErrorFormatTests(ApiCase):
    def test_validation_error_shape(self):
        self.client.force_authenticate(self.alice)
        r = self.client.post(EVENTS, event_body(tiers=[{'name': '', 'price': 1, 'total': 1}]), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.data) >= {'status', 'code', 'detail', 'errors'}, True)
        self.assertEqual((r.data['status'], r.data['code']), (400, 'validation_error'))
        self.assertIsInstance(r.data['detail'], str)
        self.assertTrue(r.data['detail'])
        self.assertIn('tiers', r.data['errors'])

    def test_sold_out_keeps_extras(self):
        self.client.force_authenticate(self.alice)
        r = self.client.post('/api/orders/', {'event': 'e7', 'items': [{'tier': 'a', 'qty': 1}]}, format='json')
        self.assertEqual(r.status_code, 409)
        self.assertEqual((r.data['status'], r.data['code'], r.data['left'], r.data['tier']), (409, 'sold_out', 0, 'a'))

    def test_not_found_and_permission(self):
        self.assertEqual(self.client.get(f'{EVENTS}nope/').data['code'], 'not_found')
        ev = self.make_event(organizer=self.alice)
        self.client.force_authenticate(self.bob)
        r = self.client.patch(f'{EVENTS}{ev.slug}/', {'title': 'x'}, format='json')
        self.assertEqual((r.status_code, r.data['code']), (403, 'permission_denied'))

    def test_csrf_errors_are_json(self):
        client = APIClient(enforce_csrf_checks=True)
        r = client.post('/api/auth/login/', {'username': 'alice', 'password': PASSWORD}, format='json')
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.json()['code'], 'csrf_failed')
        client.get('/')
        client.post('/api/auth/login/', {'username': 'alice', 'password': PASSWORD}, format='json',
                    HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
        r = client.post(EVENTS, event_body(), format='json')  # session without the header
        self.assertEqual(r.status_code, 403)
        self.assertEqual(r.data['code'], 'csrf_failed')

    def test_unknown_address_is_json(self):
        r = self.client.get('/api/no-such-thing/')  # the test runner always runs with DEBUG=False
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()['code'], 'not_found')

    def test_login_error_and_method(self):
        r = self.client.post('/api/auth/login/', {'username': 'alice', 'password': 'bad'}, format='json')
        self.assertEqual((r.status_code, r.data['code']), (400, 'invalid_credentials'))
        r = self.client.post('/api/tickets/')
        self.assertIn(r.status_code, (401, 405))
        self.assertIn('code', r.data)


# ---------------------------------------------------------------- review fixes
class ReviewFixTests(ApiCase):
    def test_settings_refuse_to_start_without_key_or_debug(self):
        import os, subprocess, sys
        env = {**os.environ, 'DJANGO_DEBUG': '', 'DJANGO_SECRET_KEY': ''}  # explicit empties win over any .env
        r = subprocess.run([sys.executable, '-c', 'import config.settings'], cwd=str(Path(__file__).parents[2]),
                           env=env, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('DJANGO_SECRET_KEY', r.stderr)

    def test_sqlite_ignores_postgres_name_and_parses_paths(self):
        self.assertEqual(str(database_config({'DB_NAME': 'eventflow'}, Path('/app'))['NAME']), str(Path('/app/db.sqlite3')))
        self.assertEqual(database_config({'DATABASE_URL': 'sqlite:////data/db.sqlite3'}, Path('/app'))['NAME'], '/data/db.sqlite3')
        self.assertEqual(database_config({'DATABASE_URL': 'sqlite:///db.sqlite3'}, Path('/app'))['NAME'], 'db.sqlite3')
        from config.env import env_int
        self.assertEqual(env_int({'N': ''}, 'N', 7), 7)
        with self.assertRaises(ImproperlyConfigured):
            env_int({'N': 'many'}, 'N', 7)

    def test_seed_if_empty_keeps_edits(self):
        ev = Event.objects.get(slug='e9')
        ev.title = 'Изменено организатором'
        ev.save()
        call_command('seed_events', '--if-empty', stdout=io.StringIO())
        self.assertEqual(Event.objects.get(slug='e9').title, 'Изменено организатором')

    def test_seed_leaves_real_accounts_alone(self):
        User.objects.filter(username='org2').delete()
        stranger = User.objects.create_user('org2', 'real@example.com', PASSWORD)
        call_command('seed_events', stdout=io.StringIO(), stderr=io.StringIO())
        stranger.refresh_from_db()
        self.assertEqual(role_of(stranger), 'visitor')  # no organizer rights handed out
        self.assertFalse(Event.objects.filter(organizer=stranger).exists())
        self.assertEqual(Event.objects.get(slug='e19').organizer_name, 'Клуб «Городские истории»')

    def test_no_password_without_debug(self):
        self.assertFalse(User.objects.get(username='anna').has_usable_password())  # tests run with DEBUG=False

    def test_category_name_without_markup(self):
        staff = User.objects.create_user('boss', 'boss@example.com', PASSWORD, is_staff=True)
        self.client.force_authenticate(staff)
        body = {'id': 'xss', 'name': '<img src=x onerror=alert(1)>', 'color': '#22AA55', 'soft': '#DDF5E6', 'lead': ''}
        r = self.client.post('/api/categories/', body, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('name', r.data['errors'])

    def test_unknown_host_is_json_400(self):
        r = self.client.get('/api/events/', HTTP_HOST='evil.example')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()['code'], 'bad_request')