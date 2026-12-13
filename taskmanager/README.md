# Task Manager — ПР 1–4 и СРСП 1

Учебный проект на чистом Django: задачи со статусом и приоритетом, JSON-маршруты и админка. С ПР 5 работа продолжается в EventFlow (`../backend`), см. [README в корне](../README.md).

## Запуск

```powershell
cd taskmanager
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_tasks
python manage.py createsuperuser
python manage.py runserver
```

Откройте http://127.0.0.1:8000/health/ и http://127.0.0.1:8000/admin/.

Тесты: `python manage.py test tasks` (14 тестов).

## Файлы

| Файл | Назначение |
|---|---|
| `manage.py` | точка входа для команд: `runserver`, `migrate`, `shell`, `createsuperuser` |
| `taskmanager/settings.py` | настройки проекта: приложения, база, язык, часовой пояс |
| `taskmanager/urls.py` | главная таблица маршрутов: `/admin/` и маршруты приложения |
| `tasks/urls.py` | маршруты приложения `tasks` |
| `tasks/views.py` | представления: принимают запрос и возвращают `JsonResponse` |
| `tasks/models.py` | модель `Task` |
| `tasks/migrations/` | история изменений схемы базы |
| `tasks/admin.py` | настройка админки |
| `tasks/management/commands/seed_tasks.py` | 12 тестовых задач |
| `orm_demo.py` | команды ORM из ПР 3 и СРСП 1 |

**Проект и приложение.** Проект `taskmanager` — это настройки и общие маршруты. Приложение `tasks` — отдельный модуль с моделями, представлениями и маршрутами. В одном проекте может быть несколько приложений.

## ПР 1. Первый проект

```powershell
pip install Django
django-admin startproject taskmanager .
python manage.py startapp tasks
```

`tasks` добавлен в `INSTALLED_APPS`. Маршрут `/health/`:

```python
def health(request):
    return JsonResponse({'status': 'ok'})
```

```
GET /health/ -> 200 {"status": "ok"}
```

Django находит представление так: `ROOT_URLCONF` → `taskmanager/urls.py` → `include('tasks.urls')` → первая совпавшая строка `path(...)`.

## ПР 2. URL, Views, GET и POST

| Маршрут | Ответ |
|---|---|
| `GET /` | список маршрутов |
| `GET /about/` | описание проекта |
| `GET /tasks/` | список задач; фильтры `?status=` и `?priority=` |
| `GET /tasks/<id>/` | задача или 404 в JSON |
| `POST /echo/` | присланный JSON без изменений; неверный JSON — 400 |

На ПР 2 `/tasks/` отдавал список из Python, до подключения базы:

```python
TASKS = [{'id': 1, 'title': 'Установить Django', 'status': 'done'}, ...]
```

С ПР 3 тот же маршрут читает задачи из базы.

**CSRF.** Защита включена для всего сайта (`CsrfViewMiddleware`). От проверки освобождён только учебный `/echo/` декоратором `@csrf_exempt`; он ничего не меняет в базе. Тест `test_csrf_still_on_elsewhere` проверяет, что остальные POST-запросы без токена получают 403.

Проверка через curl или Postman:

```powershell
curl.exe -X POST http://127.0.0.1:8000/echo/ -H "Content-Type: application/json" -d "{\"name\": \"Алия\", \"tags\": [1, 2]}"
```

Результаты:

```
GET /tasks/?status=done&priority=high -> 200 {"count": 2, "results": [{"id": 2, "title": "Создать проект taskmanager", ...}, ...]}
GET /tasks/999/ -> 404 {"error": "not_found", "detail": "Задача 999 не найдена"}
POST /echo/ -> 200 {"name": "Алия", "tags": [1, 2]}
POST /echo/ (тело "{bad json") -> 400 {"error": "invalid_json", "detail": "Тело запроса не является JSON: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)"}
```

## ПР 3. Модель и SQLite

Модель `Task`: `title`, `description`, `status` (`todo`, `in_progress`, `done`), `created_at`.

```powershell
python manage.py makemigrations
python manage.py migrate
```

Команды ORM — в [orm_demo.py](orm_demo.py). Запуск: `python manage.py shell -c "exec(open('orm_demo.py', encoding='utf-8').read())"` или по строкам в `python manage.py shell`.

```python
Task.objects.create(title='Задача 1', description='Создана в Django Shell', status='todo')  # и ещё четыре
Task.objects.get(title='Задача 1')                 # одна запись; если её нет — исключение DoesNotExist
Task.objects.filter(status='done')                 # список, может быть пустым
Task.objects.order_by('created_at')                # по дате, сначала старые
t = Task.objects.get(title='Задача 2'); t.status = 'in_progress'; t.save()
Task.objects.filter(title='Задача 5').delete()
```

Результат после `seed_tasks` (12 задач) и этих команд:

```
Всего задач: 17
get: Задача 1
status=done: ['Задача 5', 'Задача 4', 'Маршрут /health/', 'Добавить приложение tasks', 'Создать проект taskmanager', 'Установить Django']
по дате: ['Установить Django', 'Создать проект taskmanager', 'Добавить приложение tasks', 'Маршрут /health/', 'Маршруты /about/ и /tasks/']
Задача 2 теперь: in_progress
Задача 5 существует: False
```

Данные попадают в SQLite при `save()`, `create()`, `update()` и `delete()`; QuerySet сам по себе запрос не выполняет, пока его не перебрали.

## ПР 4. Django Admin

```powershell
python manage.py createsuperuser
```

```python
@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'status', 'priority', 'created_at']
    list_filter = ['status', 'priority']
    search_fields = ['title']
```

В `/admin/tasks/task/` есть столбцы названия, статуса, приоритета и даты, фильтры справа и поиск по названию. Создание, изменение и удаление — кнопками админки. Без входа админка перенаправляет на страницу входа (тест `test_admin_needs_login`).

Админка — внутренний инструмент для сотрудников с правами `is_staff`. Публичный API отдаёт данные внешним клиентам и сам решает, что им показывать.

## СРСП 1. Приоритет, фильтры и запросы

1. Поле `priority` (`low`, `medium`, `high`) добавлено отдельной миграцией [0002_task_priority.py](tasks/migrations/0002_task_priority.py) со значением по умолчанию `medium`, поэтому существующие задачи сохраняются. Это проверяет тест `PriorityMigrationTests`: он откатывает базу к `0001`, создаёт задачу и применяет `0002`.
2. В админке добавлены фильтр по `priority` и поиск по `title`.
3. `python manage.py seed_tasks` создаёт 12 задач с разными статусами и приоритетами.
4. Фильтр по двум условиям и сортировка по дате:

```python
Task.objects.filter(status='todo', priority='high').order_by('-created_at')
```

```
todo + high: ['Применить миграции']
SQL: SELECT ... FROM "tasks_task" WHERE ("tasks_task"."priority" = high AND "tasks_task"."status" = todo) ORDER BY "tasks_task"."created_at" DESC
```

Использованные команды:

```powershell
python manage.py makemigrations tasks
python manage.py migrate
python manage.py seed_tasks
python manage.py shell
python manage.py test tasks
```
