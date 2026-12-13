"""Custom DRF permission classes (ПР 12). See the access matrix in README.md."""
from rest_framework import permissions

from .roles import can_publish


class CanPublishEvents(permissions.BasePermission):
    """Anyone may read; only organizers and administrators may create or change events."""

    message = 'Создавать и изменять события могут только организаторы'

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return can_publish(request.user)


class IsEventOwnerOrStaff(permissions.BasePermission):
    """An organizer changes only their own events; an administrator changes any."""

    message = 'Изменять событие может только его организатор или администратор'

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        if request.user.is_staff:
            return True
        return obj.organizer_id is not None and obj.organizer_id == request.user.id


class IsStaffOrReadOnly(permissions.BasePermission):
    """Reference data (categories): everyone reads, administrators write."""

    message = 'Изменять категории может только администратор'

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_staff)
