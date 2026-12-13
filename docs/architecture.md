# Архитектура EventFlow

```mermaid
flowchart LR
    subgraph Клиенты
        B[Браузер: сайт EventFlow<br/>eventflow/ — HTML, CSS, JS]
        P[Postman / другие клиенты]
    end
    subgraph "Django (backend/)"
        U[config/urls.py] --> A[/api/ — events/urls.py/]
        U --> S[Статика сайта и /admin/]
        A --> V[ViewSet'ы и APIView<br/>events/views.py, auth_views.py]
        V --> PERM[Права: permissions.py, roles.py]
        V --> F[Фильтры, поиск, сортировка<br/>filters.py, pagination.py]
        V --> SER[Сериализаторы и валидация<br/>serializers.py]
        V --> SVC[Покупка билетов<br/>services.py]
        SER --> M[Модели<br/>models.py]
        SVC --> M
        ERR[Единый формат ошибок<br/>errors.py] -.-> V
    end
    DB[(SQLite локально<br/>PostgreSQL в Docker)]
    B -- "сессия + CSRF" --> U
    P -- "JWT Bearer" --> U
    M --> DB
```

## Слои

| Слой | Файлы | Что делает |
|---|---|---|
| Настройки | `backend/config/settings.py`, `config/env.py` | всё, что отличается между машинами, берётся из переменных окружения (`.env`) |
| Маршруты | `config/urls.py`, `events/urls.py` | `/api/…`, `/admin/`, файлы сайта; JSON для 404 и 500 |
| Представления | `events/views.py`, `events/auth_views.py` | CRUD событий и категорий, заказ, билеты, регистрация, вход, JWT, профиль |
| Права | `events/permissions.py`, `events/roles.py` | роли через группы Django, проверка владельца события |
| Списки | `events/filters.py`, `events/pagination.py` | django-filter, поиск, сортировка, страницы по 5 |
| Данные | `events/serializers.py`, `events/models.py` | проверка входных данных и правила предметной области |
| Покупка | `events/services.py` | транзакция, условный `UPDATE` мест, защита от повторного заказа и смены цены |
| Ошибки | `events/errors.py` | один формат `{status, code, detail, errors}` для всех ошибок API |
| Демо-данные | `events/management/commands/seed_events.py`, `seed_data.json` | 24 события, 32 тарифа, 5 пользователей, 3 роли |

## Аутентификация

- **Сайт** работает в том же домене, что и API, и пользуется сессией Django с CSRF-защитой: `/api/auth/register|login|logout|me/`.
- **API-клиенты** (Postman, мобильное приложение) получают JWT: `POST /api/token/` → `access` на 30 минут и `refresh` на сутки. Запросы с `Authorization: Bearer …` CSRF не требуют.
- Без входа: 401 с `code: not_authenticated`. Вход есть, но прав нет: 403 с `code: permission_denied`.

## Запуск в Docker

```mermaid
flowchart LR
    C[docker compose up] --> DBC[db: postgres:16-alpine<br/>том pgdata]
    C --> W[web: python:3.12-slim<br/>entrypoint.sh]
    W -- "ждёт healthcheck" --> DBC
    W --> M1[migrate] --> M2[seed_events, если SEED_DEMO=1] --> G[gunicorn :8000]
```

Образ собирает и API, и сайт; статика админки отдаётся через WhiteNoise. Секреты передаются только через `.env`, которого нет в Git.
