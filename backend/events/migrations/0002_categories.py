from django.db import migrations

# A literal copy: migrations must not import app code that may change later.
CATEGORIES = [
    ('music', 'Музыка', '#6C4DF5', '#D9D0FF', 'Концерты, джаз, электроника и камерные вечера.'),
    ('talks', 'Лекции', '#00A389', '#B8F0E0', 'Открытые лекции, книжные клубы и научпоп.'),
    ('art', 'Искусство', '#F2416B', '#FFC9D5', 'Выставки, мастер-классы и кино под открытым небом.'),
    ('sport', 'Спорт', '#FF7A1A', '#FFD6B5', 'Забеги, турниры и тренировки на свежем воздухе.'),
    ('food', 'Еда', '#E2A800', '#FFE9A6', 'Ужины от шефов, фестивали и гастровечера.'),
    ('tech', 'IT', '#1C8FE8', '#C2E3FF', 'Митапы, хакатоны и конференции.'),
]


def add_categories(apps, schema_editor):
    Category = apps.get_model('events', 'Category')
    for sort, (slug, name, color, soft, lead) in enumerate(CATEGORIES):
        Category.objects.update_or_create(
            slug=slug, defaults={'name': name, 'color': color, 'soft': soft, 'lead': lead, 'sort': sort}
        )


def remove_categories(apps, schema_editor):
    apps.get_model('events', 'Category').objects.filter(slug__in=[c[0] for c in CATEGORIES]).delete()


class Migration(migrations.Migration):
    dependencies = [('events', '0001_initial')]
    operations = [migrations.RunPython(add_categories, remove_categories)]
