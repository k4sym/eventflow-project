from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    """ПР 4 and СРСП 1: columns, filters by status and priority, search by title."""

    list_display = ['title', 'status', 'priority', 'created_at']
    list_filter = ['status', 'priority']
    search_fields = ['title']
    date_hierarchy = 'created_at'
