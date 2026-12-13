from django.db import migrations

# Literal names: migrations must not import app code that may change later.
ORGANIZERS = 'Организаторы'
VISITORS = 'Посетители'


def add_roles(apps, schema_editor):
    Group = apps.get_model('auth', 'Group')
    User = apps.get_model('auth', 'User')
    organizers, _ = Group.objects.get_or_create(name=ORGANIZERS)
    visitors, _ = Group.objects.get_or_create(name=VISITORS)
    # Least privilege: only people who already published events keep publishing; everyone else becomes a visitor.
    for user in User.objects.filter(is_staff=False):
        publishes = apps.get_model('events', 'Event').objects.filter(organizer=user).exists()
        user.groups.add(organizers if publishes else visitors)


def remove_roles(apps, schema_editor):
    apps.get_model('auth', 'Group').objects.filter(name__in=[ORGANIZERS, VISITORS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('events', '0003_order_idempotency'),
        ('auth', '0012_alter_user_first_name_max_length'),
    ]
    operations = [migrations.RunPython(add_roles, remove_roles)]
