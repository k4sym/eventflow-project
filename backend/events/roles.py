"""User roles (ПР 12). Organizer and visitor are Django groups; administrator is Django's own is_staff flag."""
from django.contrib.auth.models import Group

ORGANIZERS = 'Организаторы'
VISITORS = 'Посетители'

ADMIN, ORGANIZER, VISITOR = 'admin', 'organizer', 'visitor'
GROUP_OF = {ORGANIZER: ORGANIZERS, VISITOR: VISITORS}


def ensure_groups():
    return {role: Group.objects.get_or_create(name=name)[0] for role, name in GROUP_OF.items()}


def role_of(user):
    if not user or not user.is_authenticated:
        return None
    if user.is_staff:
        return ADMIN
    names = {g.name for g in user.groups.all()}
    return ORGANIZER if ORGANIZERS in names else VISITOR


def can_publish(user):
    return role_of(user) in (ADMIN, ORGANIZER)


def set_role(user, role):
    """Put a user into exactly one of the two groups."""
    groups = ensure_groups()
    user.groups.remove(*groups.values())
    user.groups.add(groups[role])
