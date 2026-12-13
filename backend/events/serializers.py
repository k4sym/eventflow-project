"""JSON shapes mirror the frontend's raw event / ticket objects (eventflow/js/data.js)."""
import re
import secrets
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from .models import MAX_CAPACITY, MAX_PRICE, Category, Event, Ticket, TicketTier

MAX_DESC_TOTAL = 10_000
CONTROL_CHARS = re.compile(r'[\x00-\x1f\x7f]')


def _one_line(value):
    value = CONTROL_CHARS.sub(' ', value).strip()
    if not value and value is not None:
        raise serializers.ValidationError('Поле не может быть пустым')
    return value


def _hhmm(dt):
    return timezone.localtime(dt).strftime('%H:%M')


HEX_COLOR = r'^#[0-9A-Fa-f]{6}$'


class CategorySerializer(serializers.ModelSerializer):
    id = serializers.RegexField(
        r'^[a-z0-9-]{2,20}$', source='slug',
        validators=[UniqueValidator(Category.objects.all(), message='Категория с таким id уже есть')],
        error_messages={'invalid': 'id: латинские строчные буквы, цифры и дефис, от 2 до 20 символов'},
    )
    color = serializers.RegexField(HEX_COLOR, error_messages={'invalid': 'Цвет в формате #RRGGBB'})
    soft = serializers.RegexField(HEX_COLOR, error_messages={'invalid': 'Цвет в формате #RRGGBB'})
    events_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'color', 'soft', 'lead', 'sort', 'events_count']
        extra_kwargs = {'sort': {'required': False}}

    def get_events_count(self, obj):
        return obj.events.count()

    def validate_id(self, value):
        if self.instance is not None and value != self.instance.slug:
            raise serializers.ValidationError('id категории нельзя изменить: на него ссылаются события')
        return value

    def validate_name(self, value):
        value = _one_line(value)
        if re.search(r'[<>&"]', value):
            raise serializers.ValidationError('Название не может содержать символы < > & "')
        return value

    def validate_lead(self, value):
        value = CONTROL_CHARS.sub(' ', value).strip()
        if re.search(r'[<>&"]', value):
            raise serializers.ValidationError('Описание не может содержать символы < > & "')
        return value

    @transaction.atomic
    def update(self, instance, validated):
        renamed = 'name' in validated and validated['name'] != instance.name
        instance = super().update(instance, validated)
        if renamed:  # the category name is part of every event's search text
            for event in instance.events.select_related('category'):
                event.save(update_fields=[])
        return instance


class CategoryBriefSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source='slug')

    class Meta:
        model = Category
        fields = ['id', 'name', 'color']


class TierReadSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source='code')
    total = serializers.IntegerField(source='capacity')
    left = serializers.IntegerField()

    class Meta:
        model = TicketTier
        fields = ['id', 'name', 'price', 'total', 'sold', 'left']


class EventReadSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source='slug')
    cat = serializers.CharField(source='category_id')
    date = serializers.SerializerMethodField()
    start = serializers.SerializerMethodField()
    end = serializers.SerializerMethodField()
    organizer = serializers.CharField(source='organizer_name')
    mine = serializers.SerializerMethodField()
    photo = serializers.SerializerMethodField()
    desc = serializers.SerializerMethodField()
    tiers = TierReadSerializer(many=True)
    category = CategoryBriefSerializer()  # the related record, nested (ПР 8)
    min_price = serializers.SerializerMethodField()
    sold_total = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id', 'cat', 'category', 'date', 'start', 'end', 'title', 'venue', 'address', 'organizer', 'mine',
            'photo', 'art', 'desc', 'tiers', 'min_price', 'sold_total', 'starts_at', 'ends_at',
        ]

    def get_date(self, obj):
        return timezone.localtime(obj.starts_at).date().isoformat()

    def get_start(self, obj):
        return _hhmm(obj.starts_at)

    def get_end(self, obj):
        return _hhmm(obj.ends_at)

    def get_mine(self, obj):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        return bool(user and user.is_authenticated and obj.organizer_id == user.id)

    def get_photo(self, obj):
        return obj.photo or None

    def get_desc(self, obj):
        return [p for p in obj.description.split('\n\n') if p.strip()]

    # Computed from the prefetched tiers, so the numbers are right even right after a purchase.
    def get_min_price(self, obj):
        return min((t.price for t in obj.tiers.all()), default=0)

    def get_sold_total(self, obj):
        return sum(t.sold for t in obj.tiers.all())


class TierWriteSerializer(serializers.Serializer):
    id = serializers.CharField(max_length=8, required=False)  # existing tier code, PATCH only
    name = serializers.CharField(max_length=60, trim_whitespace=True)
    price = serializers.IntegerField(min_value=0, max_value=MAX_PRICE)
    total = serializers.IntegerField(min_value=1, max_value=MAX_CAPACITY)


class EventWriteSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=90)
    cat = serializers.SlugRelatedField(slug_field='slug', queryset=Category.objects.all())
    date = serializers.DateField()
    start = serializers.TimeField(format='%H:%M', input_formats=['%H:%M'])
    end = serializers.TimeField(format='%H:%M', input_formats=['%H:%M'])
    venue = serializers.CharField(max_length=120)
    address = serializers.CharField(max_length=200, required=False, allow_blank=True, default='')
    desc = serializers.ListField(
        child=serializers.CharField(max_length=2000), max_length=20, required=False, default=list
    )
    art = serializers.ChoiceField(choices=[0, 1, 2, 3], required=False, allow_null=True, default=None)
    tiers = TierWriteSerializer(many=True, min_length=1, max_length=10)

    def _value(self, attrs, key):
        """The new value, or the stored one on a partial update."""
        if key in attrs:
            return attrs[key]
        ev = self.instance
        local = timezone.localtime
        return {
            'date': local(ev.starts_at).date(),
            'start': local(ev.starts_at).time().replace(second=0, microsecond=0),
            'end': local(ev.ends_at).time().replace(second=0, microsecond=0),
        }[key]

    def validate_title(self, value):
        return _one_line(value)

    def validate_venue(self, value):
        return _one_line(value)

    def validate_address(self, value):
        return CONTROL_CHARS.sub(' ', value).strip()

    def validate_desc(self, value):
        value = [p.strip() for p in value if p.strip()]
        if sum(len(p) for p in value) > MAX_DESC_TOTAL:
            raise serializers.ValidationError('Описание слишком длинное')
        return value

    def validate_tiers(self, value):
        names = [t['name'].casefold() for t in value]
        if len(names) != len(set(names)):
            raise serializers.ValidationError('Названия тарифов должны различаться')
        ids = [t['id'] for t in value if 'id' in t]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError('Тариф указан дважды')
        return value

    def validate(self, attrs):
        if self.instance is None or {'date', 'start', 'end'} & attrs.keys():
            day, start, end = (self._value(attrs, k) for k in ('date', 'start', 'end'))
            if start == end:
                raise serializers.ValidationError({'end': 'Окончание должно отличаться от начала'})
            date_changed = self.instance is None or (
                'date' in attrs and attrs['date'] != timezone.localtime(self.instance.starts_at).date()
            )
            if date_changed and day < timezone.localdate():
                raise serializers.ValidationError({'date': 'Дата уже прошла'})
            tz = timezone.get_current_timezone()
            starts = timezone.make_aware(datetime.combine(day, start), tz)
            ends = timezone.make_aware(datetime.combine(day, end), tz)
            if ends <= starts:  # ends after midnight, as on the frontend
                ends += timedelta(days=1)
            attrs['starts_at'], attrs['ends_at'] = starts, ends
        return attrs

    # ---- persistence ----
    def _event_fields(self, attrs):
        mapping = {'title': 'title', 'cat': 'category', 'venue': 'venue', 'address': 'address',
                   'art': 'art', 'starts_at': 'starts_at', 'ends_at': 'ends_at'}
        out = {model: attrs[api] for api, model in mapping.items() if api in attrs}
        if 'desc' in attrs:
            out['description'] = '\n\n'.join(attrs['desc'])
        return out

    @transaction.atomic
    def create(self, validated):
        user = self.context['request'].user
        event = Event.objects.create(
            slug='c' + secrets.token_hex(5),
            organizer=user,
            organizer_name=(user.get_full_name() or user.username)[:120],
            **self._event_fields(validated),
        )
        TicketTier.objects.bulk_create([
            TicketTier(event=event, code=f't{i}', name=t['name'], price=t['price'], capacity=t['total'], position=i)
            for i, t in enumerate(validated['tiers'])
        ])
        return event

    @transaction.atomic
    def update(self, event, validated):
        changed = self._event_fields(validated)
        for field, value in changed.items():
            setattr(event, field, value)
        if changed:
            event.save(update_fields=[*changed, 'updated_at'])
        if 'tiers' in validated:
            self._sync_tiers(event, validated['tiers'])
        return event

    def _sync_tiers(self, event, incoming):
        current = {t.code: t for t in event.tiers.select_for_update()}
        keep = set()
        for pos, data in enumerate(incoming):
            code = data.get('id')
            if code is not None and code not in current:
                raise serializers.ValidationError({'tiers': f'Тариф «{code}» не найден'})
            if code is None:
                code = 'n' + secrets.token_hex(3)  # fresh code: an old one may sit in someone's open checkout
                tier = TicketTier.objects.create(event=event, code=code, name=data['name'], price=data['price'],
                                                 capacity=data['total'], position=pos)
                current[code] = tier
                keep.add(code)
                continue
            keep.add(code)
            # Lower the capacity only if it still covers the seats sold, checked in the same UPDATE.
            updated = TicketTier.objects.filter(pk=current[code].pk, sold__lte=data['total']).update(
                name=data['name'], price=data['price'], capacity=data['total'], position=pos
            )
            if updated != 1:
                raise serializers.ValidationError(
                    {'tiers': f'У тарифа «{data["name"]}» уже продано больше {data["total"]} мест'}
                )
        for code, tier in current.items():
            if code in keep:
                continue
            if tier.sold > 0 or tier.tickets.exists():
                raise serializers.ValidationError({'tiers': f'Тариф «{tier.name}» нельзя удалить: билеты проданы'})
            tier.delete()


class HolderSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    email = serializers.EmailField(max_length=254)


class StrictIntegerField(serializers.IntegerField):
    """Rejects booleans and floats, which IntegerField would quietly coerce (True -> 1, 2.0 -> 2)."""

    def to_internal_value(self, data):
        if isinstance(data, bool) or isinstance(data, float):
            self.fail('invalid')
        return super().to_internal_value(data)


class OrderItemSerializer(serializers.Serializer):
    tier = serializers.CharField(max_length=8)
    qty = StrictIntegerField(min_value=1, max_value=10)


class OrderCreateSerializer(serializers.Serializer):
    event = serializers.CharField(max_length=32)
    idempotency_key = serializers.RegexField(r'^[A-Za-z0-9-]{8,64}$', required=False)
    expected_total = StrictIntegerField(min_value=0, required=False)
    items = OrderItemSerializer(many=True, min_length=1, max_length=10)
    holder = HolderSerializer(required=False)

    def validate_items(self, items):
        tiers = [i['tier'] for i in items]
        if len(tiers) != len(set(tiers)):
            raise serializers.ValidationError('Тариф указан дважды')
        if sum(i['qty'] for i in items) > 10:
            raise serializers.ValidationError('За один раз можно купить не больше 10 билетов')
        return items


class TicketReadSerializer(serializers.ModelSerializer):
    id = serializers.CharField()
    eventId = serializers.CharField(source='tier.event.slug')
    tierName = serializers.CharField(source='tier_name')
    holder = serializers.CharField(source='order.holder_name')
    email = serializers.CharField(source='order.holder_email')
    createdAt = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = ['id', 'code', 'eventId', 'tierName', 'price', 'holder', 'email', 'createdAt']

    def get_createdAt(self, obj):
        return int(obj.created_at.timestamp() * 1000)  # ms, like Date.now() on the frontend
