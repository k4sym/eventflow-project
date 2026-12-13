from django.contrib import admin

from .models import Category, Event, Order, Ticket, TicketTier


class TicketTierInline(admin.TabularInline):
    model = TicketTier
    extra = 0
    readonly_fields = ['sold']


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ['slug', 'title', 'category', 'starts_at', 'organizer_name']
    list_filter = ['category']
    search_fields = ['title', 'venue', 'slug']
    inlines = [TicketTierInline]


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 0
    readonly_fields = ['code', 'tier', 'tier_name', 'price', 'created_at']
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ['id', 'event', 'user', 'holder_name', 'total', 'created_at']
    readonly_fields = ['user', 'event', 'total', 'idempotency_key', 'created_at']
    inlines = [TicketInline]

    # Deleting an order would drop its tickets without returning the seats; orders are created only by purchases.
    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['slug', 'name', 'color', 'sort']
    search_fields = ['slug', 'name']


@admin.register(TicketTier)
class TicketTierAdmin(admin.ModelAdmin):
    list_display = ['event', 'code', 'name', 'price', 'capacity', 'sold']
    list_filter = ['event__category']
    search_fields = ['name', 'event__title']
    readonly_fields = ['sold']
