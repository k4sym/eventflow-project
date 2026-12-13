"""Creates 12 study tasks with different statuses and priorities (СРСП 1). Safe to run again."""
from django.core.management.base import BaseCommand

from tasks.models import Task

TASKS = [
    ('Установить Django', 'Создать виртуальное окружение и установить Django', 'done', 'high'),
    ('Создать проект taskmanager', 'django-admin startproject taskmanager .', 'done', 'high'),
    ('Добавить приложение tasks', 'startapp tasks и INSTALLED_APPS', 'done', 'medium'),
    ('Маршрут /health/', 'Вернуть {"status": "ok"}', 'done', 'low'),
    ('Маршруты /about/ и /tasks/', 'JSON-ответы для GET', 'in_progress', 'medium'),
    ('POST /echo/', 'Вернуть присланный JSON, 400 при ошибке', 'in_progress', 'high'),
    ('Модель Task', 'title, description, status, created_at', 'in_progress', 'medium'),
    ('Применить миграции', 'makemigrations и migrate', 'todo', 'high'),
    ('Настроить админку', 'list_display, list_filter, search_fields', 'todo', 'medium'),
    ('Поле priority', 'low, medium, high без потери данных', 'todo', 'low'),
    ('Написать README', 'Команды и результаты проверок', 'todo', 'medium'),
    ('Подготовить защиту', 'Ответы на вопросы по ПР 1–4', 'todo', 'low'),
]


class Command(BaseCommand):
    help = 'Создаёт 12 учебных задач.'

    def handle(self, *args, **options):
        created = 0
        for title, description, status, priority in TASKS:
            _, new = Task.objects.get_or_create(
                title=title, defaults={'description': description, 'status': status, 'priority': priority}
            )
            created += new
        self.stdout.write(self.style.SUCCESS(f'Создано задач: {created}, всего в базе: {Task.objects.count()}'))
