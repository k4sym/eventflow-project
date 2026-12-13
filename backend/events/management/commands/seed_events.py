"""Demo data: 24 events (e1–e18 are the website's own, e19–e24 added for ПР 9) and five users in three roles.

Dates are relative to today. Safe to run again: purchases are kept and changed passwords are never overwritten.
With --if-empty (used by Docker on every start) it does nothing once the database has events, so organizers'
edits and sold tickets are never reset by a restart.
"""
import json
import os
import secrets
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from events.models import Category, Event, TicketTier
from events.roles import ORGANIZER, VISITOR, ensure_groups, set_role

SEED_FILE = Path(__file__).resolve().parents[2] / 'seed_data.json'  # e1–e18 exported from eventflow/js/data.js
DEMO_DOMAIN = '@eventflow.local'  # demo accounts are recognised by this email; real accounts are never touched

DEMO_USERS = [
    # username, first name, role
    ('studio', None, ORGANIZER),  # the name comes from seed_data.json
    ('org2', None, ORGANIZER),
    ('anna', 'Анна Ким', VISITOR),
    ('timur', 'Тимур Абенов', VISITOR),
]


def _span(day, start, end):
    tz = timezone.get_current_timezone()
    date = timezone.localdate() + timedelta(days=day)
    s = datetime.combine(date, datetime.strptime(start, '%H:%M').time())
    e = datetime.combine(date, datetime.strptime(end, '%H:%M').time())
    if e <= s:
        e += timedelta(days=1)  # ends after midnight
    return timezone.make_aware(s, tz), timezone.make_aware(e, tz)


class Command(BaseCommand):
    help = 'Создаёт или обновляет демо-события e1–e24, группы ролей и демо-пользователей.'

    def add_arguments(self, parser):
        parser.add_argument('--demo-password', help='Пароль для демо-пользователей (studio, org2, anna, timur)')
        parser.add_argument('--admin-password', help='Пароль для суперпользователя admin')
        parser.add_argument('--if-empty', action='store_true', help='Ничего не делать, если события уже есть')

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts.get('if_empty') and Event.objects.exists():
            self.stdout.write('Демо-данные не загружены: в базе уже есть события.')
            return
        data = json.loads(SEED_FILE.read_text(encoding='utf-8'))
        ensure_groups()
        names = {'studio': data['org'], 'org2': data['extra_org']['name']}
        password = opts.get('demo_password') or os.environ.get('EF_DEMO_PASSWORD')
        self.generated = None
        if not password and settings.DEBUG:
            # No password in the repository: a fresh random one, printed once, for accounts created now.
            password = self.generated = secrets.token_urlsafe(9)
        users = {
            username: self._user(username, first or names[username], role, password)
            for username, first, role in DEMO_USERS
        }
        self._admin(opts.get('admin_password') or os.environ.get('EF_ADMIN_PASSWORD'))

        cats = {c.slug: c for c in Category.objects.all()}
        events = [(raw, users['studio'] if raw.get('mine') else None) for raw in data['events']]
        events += [({'organizer': names['org2'], **raw}, users['org2']) for raw in data['extra_events']]
        tiers_n = 0
        for raw, owner in events:
            starts, ends = _span(raw['day'], raw['start'], raw['end'])
            event, _ = Event.objects.update_or_create(
                slug=raw['id'],
                defaults=dict(
                    title=raw['title'], category=cats[raw['cat']], starts_at=starts, ends_at=ends,
                    venue=raw['venue'], address=raw.get('address', ''), description='\n\n'.join(raw['desc']),
                    organizer=owner,
                    organizer_name=raw.get('organizer') or (owner.get_full_name() if owner else ''),
                    photo=raw.get('photo') or '',
                ),
            )
            for pos, t in enumerate(raw['tiers']):
                tier = TicketTier.objects.filter(event=event, code=t['id']).first()
                bought = tier.tickets.count() if tier else 0
                TicketTier.objects.update_or_create(
                    event=event, code=t['id'],
                    defaults=dict(name=t['name'], price=t['price'], capacity=t['total'], position=pos,
                                  sold=min(t['total'], t['sold'] + bought)),
                )
                tiers_n += 1
        self.stdout.write(self.style.SUCCESS(
            f'Готово: {len(events)} событий, {tiers_n} тарифов, {sum(1 for u in users.values() if u) + 1} пользователей.'
        ))
        if self.generated and self.created_any:
            self.stdout.write(f'Пароль новых демо-пользователей (studio, org2, anna, timur): {self.generated}')

    created_any = False

    def _user(self, username, first_name, role, password):
        user, created = get_user_model().objects.get_or_create(
            username=username, defaults={'first_name': first_name, 'email': f'{username}{DEMO_DOMAIN}'}
        )
        if not created and not user.email.endswith(DEMO_DOMAIN):
            # Someone registered this login before the first seed: leave the account and its rights alone.
            self.stderr.write(f'Пропущен {username}: это не демо-аккаунт, его события остаются без владельца.')
            return None
        self.created_any |= created
        self._set_password(user, created, password)
        set_role(user, role)
        return user

    def _admin(self, password):
        user, created = get_user_model().objects.get_or_create(
            username='admin', defaults={'first_name': 'Администратор', 'email': f'admin{DEMO_DOMAIN}',
                                        'is_staff': True, 'is_superuser': True}
        )
        if not created and not user.email.endswith(DEMO_DOMAIN):
            self.stderr.write('Пропущен admin: это не демо-аккаунт.')
            return
        self._set_password(user, created, password)

    @staticmethod
    def _set_password(user, created, password):
        """New accounts get the given password (or none that works); existing ones only when one is passed."""
        if created:
            if password:
                user.set_password(password)
            else:
                user.set_unusable_password()
            user.save()
