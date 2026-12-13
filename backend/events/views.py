from django.db.models import Min, ProtectedError, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .errors import error_response
from .filters import CasefoldSearchFilter, EventFilter, EventOrderingFilter
from .models import Category, Event, Order, Ticket
from .pagination import StandardPagination
from .permissions import CanPublishEvents, IsEventOwnerOrStaff, IsStaffOrReadOnly
from .serializers import (
    CategorySerializer, EventReadSerializer, EventWriteSerializer, OrderCreateSerializer, TicketReadSerializer,
    TierReadSerializer,
)
from .services import DuplicateOrder, PurchaseError, purchase


def event_queryset():
    return (
        Event.objects.select_related('category').prefetch_related('tiers')
        .annotate(min_price=Coalesce(Min('tiers__price'), 0), sold_total=Coalesce(Sum('tiers__sold'), 0))
    )


class EventViewSet(viewsets.ModelViewSet):
    """CRUD for events (ПР 6–7). The list supports filters, search, ordering and pages (ПР 9)."""

    lookup_field = 'slug'
    lookup_url_kwarg = 'slug'
    lookup_value_regex = r'[A-Za-z0-9-]+'
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, CanPublishEvents, IsEventOwnerOrStaff]
    filter_backends = [DjangoFilterBackend, CasefoldSearchFilter, EventOrderingFilter]
    filterset_class = EventFilter
    search_fields = ['title', 'venue', 'organizer_name', 'category__name']  # documented; matched via search_text
    ordering_fields = ['starts_at', 'min_price', 'sold_total', 'title', 'created_at', 'id']
    ordering = ['starts_at']

    def get_queryset(self):
        return event_queryset()

    def filter_queryset(self, queryset):
        # Filters belong to the list. A single event is found whatever the filters say (also a past one).
        if self.action != 'list':
            return queryset
        return super().filter_queryset(queryset)

    def get_serializer_class(self):
        return EventReadSerializer if self.request.method in permissions.SAFE_METHODS else EventWriteSerializer

    def _read(self, event, code=status.HTTP_200_OK):
        event = event_queryset().get(pk=event.pk)
        return Response(EventReadSerializer(event, context={'request': self.request}).data, status=code)

    def create(self, request):
        ser = EventWriteSerializer(data=request.data, context={'request': request})
        ser.is_valid(raise_exception=True)
        return self._read(ser.save(), status.HTTP_201_CREATED)

    def update(self, request, slug=None, partial=False):
        """PUT replaces the event (every required field is needed); PATCH changes only the fields sent."""
        event = self.get_object()
        ser = EventWriteSerializer(event, data=request.data, partial=partial, context={'request': request})
        ser.is_valid(raise_exception=True)
        return self._read(ser.save())

    def partial_update(self, request, slug=None):
        return self.update(request, slug, partial=True)

    def destroy(self, request, slug=None):
        event = self.get_object()
        try:
            event.delete()
        except ProtectedError:
            return error_response(status.HTTP_409_CONFLICT, 'protected', 'У события есть проданные билеты')
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get'])
    def tiers(self, request, slug=None):
        """GET /api/events/{id}/tiers/ — the ticket tiers of one event (ПР 8)."""
        event = self.get_object()
        return Response(TierReadSerializer(event.tiers.all(), many=True).data)


class CategoryViewSet(viewsets.ModelViewSet):
    """Categories: everyone reads, administrators write (ПР 8). The list is short, so it is not paginated."""

    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    lookup_field = 'slug'
    lookup_url_kwarg = 'slug'
    lookup_value_regex = r'[a-z0-9-]+'
    permission_classes = [IsStaffOrReadOnly]
    pagination_class = None
    filter_backends = []

    @action(detail=True, methods=['get'], permission_classes=[permissions.AllowAny])
    def events(self, request, slug=None):
        """GET /api/categories/{id}/events/ — events of one category, with the same filters and pages as /api/events/."""
        category = self.get_object()
        events_view = EventViewSet(request=request, format_kwarg=None, action='list', args=(), kwargs={})
        qs = events_view.filter_queryset(event_queryset().filter(category=category))
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = EventReadSerializer(page, many=True, context={'request': request}).data
        return paginator.get_paginated_response(data)


class OrderCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = 'orders'
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        ser = OrderCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        event = get_object_or_404(Event, slug=data['event'])
        user = request.user
        holder = data.get('holder') or {
            'name': (user.get_full_name() or user.username)[:100],
            'email': user.email,
        }
        if not holder.get('email'):
            msg = 'Укажите email для билетов'
            return error_response(400, 'validation_error', msg, errors={'holder': {'email': [msg]}})
        key = data.get('idempotency_key') or None
        if key:
            done = Order.objects.filter(user=user, idempotency_key=key).first()
            if done is not None:
                return self._result(request, done, status.HTTP_200_OK)
        try:
            order = purchase(user, event, data['items'], holder, key=key, expected_total=data.get('expected_total'))
        except DuplicateOrder:
            return self._result(request, Order.objects.get(user=user, idempotency_key=key), status.HTTP_200_OK)
        except PurchaseError as err:
            return Response(err.payload(), status=err.status)
        return self._result(request, order, status.HTTP_201_CREATED)

    def _result(self, request, order, code):
        tickets = order.tickets.select_related('tier__event', 'order')
        fresh = event_queryset().get(pk=order.event_id)
        return Response(
            {
                'order': {'id': order.pk, 'total': order.total, 'created_at': order.created_at},
                'tickets': TicketReadSerializer(tickets, many=True).data,
                'event': EventReadSerializer(fresh, context={'request': request}).data,
            },
            status=code,
        )


class MyTicketsView(generics.ListAPIView):
    """The signed-in user's tickets. Not paginated: the website shows them all at once."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = TicketReadSerializer
    pagination_class = None
    filter_backends = []

    def get_queryset(self):
        return Ticket.objects.filter(order__user=self.request.user).select_related('tier__event', 'order')
