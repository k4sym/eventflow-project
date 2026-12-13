"""Runs the Postman collection (docs/postman) against the API, in order, and checks each expected status (СРСП 3–4).

A small stand-in for `newman run`: it fills {{variables}}, keeps cookies, sends the right user's JWT and copies the
values the collection's scripts save (tokens, event_id, tier_id, cat_id, the CSRF header).
"""
import json
import random
import re
import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient

from events.roles import ORGANIZER, set_role

from .base import PASSWORD, ApiCase, User

DOCS = Path(settings.BASE_DIR).parent / 'docs' / 'postman'
STATUS = re.compile(r'to\.have\.status\((\d+)\)')
SAVES = re.compile(r"\.set\('(\w+)', (?:j|pm\.response\.json\(\))\.(\w+)\)")
VAR = re.compile(r'\{\{([^}]+)\}\}')


def walk(items):
    for item in items:
        if 'item' in item:
            yield from walk(item['item'])
        else:
            yield item


def script(item, kind):
    return '\n'.join(line for e in item.get('event', []) if e['listen'] == kind for line in e['script']['exec'])


class PostmanCollectionTests(ApiCase):
    def setUp(self):
        super().setUp()
        self.collection = json.loads((DOCS / 'EventFlow.postman_collection.json').read_text(encoding='utf-8'))
        self.environment = json.loads((DOCS / 'EventFlow.local.postman_environment.json').read_text(encoding='utf-8'))
        carol = User.objects.create_user('carol', 'carol@example.com', PASSWORD)
        set_role(carol, ORGANIZER)
        User.objects.create_user('boss', 'boss@example.com', PASSWORD, is_staff=True)

    def fill(self, text, env):
        def one(m):
            name = m.group(1)
            if name == '$randomInt':
                return str(random.randint(0, 999))
            if name == '$guid':
                return str(uuid.uuid4())
            return str(env.get(name, ''))
        return VAR.sub(one, text)

    def test_environment_has_no_secrets(self):
        for v in self.environment['values']:
            if v['type'] == 'secret':
                self.assertEqual(v['value'], '', v['key'])

    def test_collection_runs_against_the_api(self):
        env = {v['key']: v['value'] for v in self.environment['values']}
        env.update(base_url='', username='alice', visitor_username='bob', other_org_username='carol',
                   admin_username='boss', password=PASSWORD, admin_password=PASSWORD)
        client = APIClient(enforce_csrf_checks=True)
        codes = []
        for item in walk(self.collection['item']):
            req = item['request']
            pre, test = script(item, 'prerequest'), script(item, 'test')
            if 'event_date' in pre:
                env['event_date'] = (timezone.localdate() + timedelta(days=5)).isoformat()
            if "set('cat_id'" in pre:
                env['cat_id'] = 'pm-test'
            if 'tier_id' in pre:
                env['tier_id'] = client.get(f"/api/events/{env['event_id']}/tiers/").json()[0]['id']
            headers = {}
            if 'X-CSRFToken' in pre:
                client.get('/api/auth/me/')
                headers['HTTP_X_CSRFTOKEN'] = client.cookies['csrftoken'].value
            auth = req.get('auth') or self.collection['auth']
            if auth['type'] == 'bearer':
                token = self.fill(auth['bearer'][0]['value'], env)
                if token:
                    headers['HTTP_AUTHORIZATION'] = f'Bearer {token}'
            for h in req['header']:
                if h['key'] != 'Content-Type':
                    headers['HTTP_' + h['key'].upper().replace('-', '_')] = self.fill(h['value'], env)
            url = self.fill(req['url']['raw'], env)
            body = self.fill(req['body']['raw'], env) if 'body' in req else ''
            resp = client.generic(req['method'], url, body, content_type='application/json', **headers)

            expected = int(STATUS.search(test).group(1))
            self.assertEqual(resp.status_code, expected, f"{item['name']}: {resp.content[:300]!r}")
            is_json = resp.content and resp['Content-Type'].startswith('application/json')
            data = resp.json() if is_json else None
            for var, field in SAVES.findall(test):
                env[var] = data[field]
            codes.append(resp.status_code)
        self.assertGreaterEqual(len(codes), 30)
        # The collection must show successful requests and every kind of error the course asks about.
        self.assertTrue({200, 201, 204, 400, 401, 403, 404, 409} <= set(codes), sorted(set(codes)))
