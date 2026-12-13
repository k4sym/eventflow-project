import io
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from events.models import Category, Event, TicketTier
from events.roles import ORGANIZER, VISITOR, set_role

User = get_user_model()
PASSWORD = 'Str0ng-pass-42'


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])  # fast tests only
class ApiCase(APITestCase):
    seed = True

    def setUp(self):
        cache.clear()  # throttle counters live in the cache
        if self.seed:
            call_command('seed_events', stdout=io.StringIO())
        self.alice = User.objects.create_user('alice', 'alice@example.com', PASSWORD, first_name='Алиса')
        self.bob = User.objects.create_user('bob', 'bob@example.com', PASSWORD)
        set_role(self.alice, ORGANIZER)  # alice publishes events
        set_role(self.bob, VISITOR)  # bob only buys tickets

    def make_event(self, organizer=None, capacity=5, sold=0, price=1000, days=1, **kw):
        start = timezone.now() + timedelta(days=days)
        ev = Event.objects.create(
            slug=kw.pop('slug', f'x{Event.objects.count()}'), title=kw.pop('title', 'Тестовое событие'),
            category=Category.objects.get(slug='music'), starts_at=start, ends_at=start + timedelta(hours=2),
            venue='Зал', organizer=organizer, organizer_name='Тест', **kw,
        )
        TicketTier.objects.create(event=ev, code='a', name='Стандарт', price=price, capacity=capacity, sold=sold)
        return ev

    def tier(self, slug, code='a'):
        return TicketTier.objects.get(event__slug=slug, code=code)
