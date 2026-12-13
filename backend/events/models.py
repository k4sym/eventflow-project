from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

MAX_PRICE = 10_000_000
MAX_CAPACITY = 100_000


class Category(models.Model):
    slug = models.SlugField(max_length=20, primary_key=True)
    name = models.CharField(max_length=40)
    color = models.CharField(max_length=7)
    soft = models.CharField(max_length=7)
    lead = models.CharField(max_length=200, blank=True)
    sort = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['sort', 'slug']
        verbose_name = 'категория'
        verbose_name_plural = 'категории'

    def __str__(self):
        return self.name


class Event(models.Model):
    ART_CHOICES = [(i, f'Узор {i}') for i in range(4)]

    slug = models.CharField(max_length=32, unique=True)
    title = models.CharField(max_length=90)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='events')
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField()
    venue = models.CharField(max_length=120)
    address = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)  # paragraphs separated by a blank line
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='events'
    )
    organizer_name = models.CharField(max_length=120)
    photo = models.CharField(max_length=200, blank=True)
    art = models.PositiveSmallIntegerField(null=True, blank=True, choices=ART_CHOICES)
    # SQLite's LIKE ignores case only for ASCII, so search runs over a casefolded copy.
    search_text = models.TextField(editable=False, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['starts_at', 'id']
        constraints = [
            models.CheckConstraint(condition=Q(ends_at__gt=F('starts_at')), name='event_ends_after_start'),
        ]
        verbose_name = 'событие'
        verbose_name_plural = 'события'

    def __str__(self):
        return f'{self.slug}: {self.title}'

    def build_search_text(self):
        return f'{self.title} {self.venue} {self.organizer_name} {self.category.name}'.casefold()

    def save(self, *args, **kwargs):
        self.search_text = self.build_search_text()
        if kwargs.get('update_fields') is not None:
            kwargs['update_fields'] = {*kwargs['update_fields'], 'search_text'}
        super().save(*args, **kwargs)


class TicketTier(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='tiers')
    code = models.CharField(max_length=8)
    name = models.CharField(max_length=60)
    price = models.PositiveIntegerField(validators=[MaxValueValidator(MAX_PRICE)])
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(MAX_CAPACITY)])
    sold = models.PositiveIntegerField(default=0)  # all sold seats: seeded base + real purchases
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['position', 'id']
        constraints = [
            models.UniqueConstraint(fields=['event', 'code'], name='tier_code_unique_per_event'),
            models.CheckConstraint(condition=Q(sold__lte=F('capacity')), name='tier_sold_lte_capacity'),
            models.CheckConstraint(condition=Q(capacity__gte=1), name='tier_capacity_positive'),
        ]
        verbose_name = 'тариф'
        verbose_name_plural = 'тарифы'

    def __str__(self):
        return f'{self.event.slug}/{self.code}: {self.name}'

    @property
    def left(self):
        return max(0, self.capacity - self.sold)


class Order(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='orders')
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name='orders')
    holder_name = models.CharField(max_length=100)
    holder_email = models.EmailField()
    total = models.PositiveIntegerField(default=0)
    # Sent by the client once per checkout: a retried request returns the first order instead of buying twice.
    idempotency_key = models.CharField(max_length=64, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        constraints = [
            models.UniqueConstraint(fields=['user', 'idempotency_key'], name='order_idempotency_unique',
                                    condition=Q(idempotency_key__isnull=False)),
        ]
        verbose_name = 'заказ'
        verbose_name_plural = 'заказы'


class Ticket(models.Model):
    """One row per seat: every ticket has its own QR code."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='tickets')
    tier = models.ForeignKey(TicketTier, on_delete=models.PROTECT, related_name='tickets')
    code = models.CharField(max_length=16, unique=True)
    price = models.PositiveIntegerField()  # snapshot at purchase time
    tier_name = models.CharField(max_length=60)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        verbose_name = 'билет'
        verbose_name_plural = 'билеты'

    def __str__(self):
        return self.code
