# EventFlow — бэкенд

Django 6.1 + Django REST Framework. Сервер отдаёт и сайт (`/`), и API (`/api/`).

Запуск, API, параметры списков, роли и матрица прав описаны в [README в корне проекта](../README.md).

Коротко:

```powershell
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_events
python manage.py runserver
python manage.py test events
```

## Устройство

| Файл | Что внутри |
|---|---|
| `config/settings.py`, `config/env.py` | настройки из переменных окружения, SQLite или PostgreSQL |
| `events/models.py` | Category, Event, TicketTier, Order, Ticket |
| `events/serializers.py` | формат JSON и проверки входных данных |
| `events/views.py` | события, категории, заказ, билеты |
| `events/auth_views.py` | регистрация, вход, JWT, профиль |
| `events/filters.py`, `events/pagination.py` | фильтры, поиск, сортировка, страницы |
| `events/permissions.py`, `events/roles.py` | роли и права |
| `events/services.py` | покупка билетов в одной транзакции |
| `events/errors.py` | единый формат ошибок |
| `events/management/commands/seed_events.py` | демо-данные |
| `events/tests/` | тесты API |
| `entrypoint.sh` | запуск в Docker: миграции, демо-данные, gunicorn |
