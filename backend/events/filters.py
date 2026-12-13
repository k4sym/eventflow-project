"""Filtering, search and ordering for the event list (ПР 9), built on django-filter and DRF filter backends.

The website's original parameters stay as aliases: q (= search), sort=date|price|popular (= ordering), cat, when, free.
"""
import re
from datetime import timedelta

import django_filters as df
from django_filters.widgets import BooleanWidget
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.filters import OrderingFilter, SearchFilter


def _days(when, today):
    week = [today + timedelta(days=i) for i in range(7)]
    if when in ('', 'all'):
        return None
    if when == 'week':
        return week
    if when == 'weekend':
        return [d for d in week if d.weekday() >= 5]
    alias = {'today': 'd0', 'tomorrow': 'd1'}.get(when, when)
    m = re.fullmatch(r'd([0-6])', alias)
    if not m:
        raise ValidationError({'when': ['Неизвестный период. Допустимо: all, today, tomorrow, d0…d6, weekend, week']})
    return [today + timedelta(days=int(m.group(1)))]


def _csv(value, limit):
    return [v.strip() for v in value.split(',') if v.strip()][:limit]


class Flag(df.BooleanFilter):
    """Accepts 1/0 and true/false (the default select widget only knows true/false)."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('widget', BooleanWidget)
        super().__init__(*args, **kwargs)


class EventFilter(df.FilterSet):
    cat = df.CharFilter(method='filter_cat', label='Категории через запятую: music,art')
    category = df.CharFilter(method='filter_cat', label='То же, что cat')
    date_from = df.DateFilter(field_name='starts_at', lookup_expr='date__gte', label='Не раньше даты (ГГГГ-ММ-ДД)')
    date_to = df.DateFilter(field_name='starts_at', lookup_expr='date__lte', label='Не позже даты (ГГГГ-ММ-ДД)')
    price_min = df.NumberFilter(field_name='min_price', lookup_expr='gte', label='Минимальная цена от')
    price_max = df.NumberFilter(field_name='min_price', lookup_expr='lte', label='Минимальная цена до')
    free = Flag(method='filter_free', label='Только бесплатные')
    when = df.CharFilter(method='filter_when', label='all, today, tomorrow, d0…d6, weekend, week')
    mine = Flag(method='filter_mine', label='Только события текущего пользователя')
    organizer = df.CharFilter(field_name='organizer__username', lookup_expr='iexact', label='Логин организатора')
    ids = df.CharFilter(method='filter_ids', label='Конкретные события через запятую, в том числе прошедшие')
    include_past = Flag(method='skip', label='Показывать прошедшие события')

    def filter_cat(self, qs, name, value):
        return qs.filter(category_id__in=_csv(value, 10))

    def filter_free(self, qs, name, value):
        return qs.filter(min_price=0) if value else qs.exclude(min_price=0)

    def filter_when(self, qs, name, value):
        days = _days(value, timezone.localdate())
        # With USE_TZ, __date converts to the current time zone (Asia/Almaty) before comparing.
        return qs if days is None else qs.filter(starts_at__date__in=days)

    def filter_mine(self, qs, name, value):
        if not value:
            return qs
        user = self.request.user if self.request else None
        return qs.filter(organizer=user) if user and user.is_authenticated else qs.none()

    def filter_ids(self, qs, name, value):
        return qs.filter(slug__in=_csv(value, 200))

    def skip(self, qs, name, value):
        return qs  # read in filter_queryset

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        data = self.form.cleaned_data
        if not data.get('ids') and not data.get('include_past'):
            # Upcoming by default, counted from the start of today: the home timeline still shows tonight's finished events.
            start_of_today = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
            qs = qs.filter(ends_at__gt=start_of_today)
        return qs


class CasefoldSearchFilter(SearchFilter):
    """?search= (or the old ?q=) over title, venue, organizer and category name.

    SQLite's LIKE ignores case only for ASCII, so every word is matched against a casefolded copy (Event.search_text).
    """

    def get_search_terms(self, request):
        raw = request.query_params.get(self.search_param) or request.query_params.get('q') or ''
        return [t.casefold() for t in raw.replace('\x00', '')[:100].split()][:10]

    def filter_queryset(self, request, queryset, view):
        for term in self.get_search_terms(request):
            queryset = queryset.filter(search_text__contains=term)
        return queryset


class EventOrderingFilter(OrderingFilter):
    """?ordering=starts_at,-min_price… or the old ?sort=date|price|popular. Always ends with id, so pages never overlap."""

    SORTS = {
        'date': ['starts_at'],
        'price': ['min_price', 'starts_at'],
        'popular': ['-sold_total', 'starts_at'],
    }

    def get_ordering(self, request, queryset, view):
        params = request.query_params
        if params.get(self.ordering_param):
            ordering = super().get_ordering(request, queryset, view)
        elif params.get('sort'):
            sort = params['sort']
            if sort not in self.SORTS:
                raise ValidationError({'sort': ['Неизвестная сортировка. Допустимо: date, price, popular']})
            ordering = self.SORTS[sort]
        else:
            ordering = None
        ordering = list(ordering or ['starts_at'])
        if not {'id', '-id'} & set(ordering):
            ordering.append('id')
        return ordering
