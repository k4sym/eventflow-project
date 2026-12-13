"""Ticket purchase: the only place that changes TicketTier.sold for a sale."""
import secrets

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from .errors import error_body
from .models import Order, Ticket, TicketTier

CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'


class PurchaseError(Exception):
    status = 400
    code = 'purchase_error'

    def payload(self, **extra):
        return error_body(self.status, self.code, str(self), **extra)


class InvalidItems(PurchaseError):
    code = 'invalid_items'


class EventEnded(PurchaseError):
    status = 409
    code = 'event_ended'


class PriceChanged(PurchaseError):
    status = 409
    code = 'price_changed'


class DuplicateOrder(Exception):
    """The same idempotency key raced in twice; the caller returns the order that won."""


class SoldOut(PurchaseError):
    status = 409
    code = 'sold_out'

    def __init__(self, tier, left):
        self.tier, self.left = tier, left
        super().__init__(f'Осталось мест: {left}' if left else 'Билеты этого тарифа закончились')

    def payload(self):
        return super().payload(tier=self.tier, left=self.left)


def new_ticket_code():
    body = ''.join(secrets.choice(CODE_ALPHABET) for _ in range(4))
    return f'EF-{body}-{10 + secrets.randbelow(90)}'


def _create_tickets(tickets, attempts=3):
    """Insert tickets; on a (very unlikely) code collision, regenerate the codes and retry."""
    for attempt in range(attempts):
        try:
            with transaction.atomic():
                Ticket.objects.bulk_create(tickets)
            return
        except IntegrityError:
            if attempt == attempts - 1:
                raise
            for t in tickets:
                t.code = new_ticket_code()


def purchase(user, event, items, holder, key=None, expected_total=None):
    """items: [{'tier': code, 'qty': int}] (already validated). Raises PurchaseError; rolls back everything."""
    try:
        return _purchase(user, event, items, holder, key, expected_total)
    except IntegrityError:
        if key and Order.objects.filter(user=user, idempotency_key=key).exists():
            raise DuplicateOrder from None
        raise


@transaction.atomic
def _purchase(user, event, items, holder, key, expected_total):
    if event.ends_at <= timezone.now():
        raise EventEnded('Событие уже закончилось')

    codes = [it['tier'] for it in items]
    tiers = {
        t.code: t
        for t in TicketTier.objects.select_for_update().filter(event=event, code__in=codes).order_by('pk')
    }
    if len(tiers) != len(set(codes)):
        raise InvalidItems('Такого тарифа у события нет')

    # What the buyer saw must still be true: an organizer may have changed a price meanwhile.
    if expected_total is not None and expected_total != sum(tiers[it['tier']].price * it['qty'] for it in items):
        raise PriceChanged('Цена изменилась. Закройте окно и проверьте сумму ещё раз')

    order = Order.objects.create(user=user, event=event, holder_name=holder['name'], holder_email=holder['email'],
                                 idempotency_key=key)
    total, new = 0, []
    for it in items:
        tier, qty = tiers[it['tier']], it['qty']
        # Check and increment in one UPDATE, so two buyers can never both take the last seat.
        updated = TicketTier.objects.filter(pk=tier.pk, sold__lte=F('capacity') - qty).update(sold=F('sold') + qty)
        if updated != 1:
            tier.refresh_from_db(fields=['sold', 'capacity'])
            raise SoldOut(tier.code, tier.left)
        total += tier.price * qty  # price comes from the database only
        new += [
            Ticket(order=order, tier=tier, price=tier.price, tier_name=tier.name, code=new_ticket_code())
            for _ in range(qty)
        ]
    _create_tickets(new)
    order.total = total
    order.save(update_fields=['total'])
    return order
