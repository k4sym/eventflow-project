# EventFlow — афиша событий и продажа билетов

Сквозной проект курса «Backend Framework Django» (ПР 1–15, СРСП 1–4).

- `taskmanager/` — учебный Task Manager для ПР 1–4 и СРСП 1 (чистый Django, без DRF). Свой [README](taskmanager/README.md).
- `backend/` — API EventFlow на Django REST Framework для ПР 5–15 и СРСП 2–4.
- `eventflow/` — сайт афиши (HTML, CSS, JS), который работает поверх этого API.
- `docs/` — [ER-диаграмма](docs/er.md), [архитектура](docs/architecture.md), [примеры запросов и ответов](docs/api-examples.md), [коллекция Postman](docs/postman/), [результаты тестов](docs/test-results.txt).

## Предметная область

Городская афиша: организаторы публикуют события с тарифами билетов, посетители ищут события и покупают билеты.

**Функции системы**

1. Афиша с фильтрами по категории, дате, цене и бесплатным событиям, поиском и сортировкой.
2. Страница события с тарифами и остатком мест.
3. Покупка билетов: места не продаются сверх лимита, повторный запрос не создаёт второй заказ, смена цены во время оформления обнаруживается.
4. «Мои билеты» с кодами билетов.
5. Кабинет организатора: создание, изменение и удаление своих событий.
6. Регистрация с выбором роли, вход на сайте и JWT для API-клиентов.
7. Администратор управляет категориями и любыми событиями, в том числе через `/admin/`.

**Сущности:** Category, Event, TicketTier, Order, Ticket и стандартные User и Group. Подробно — в [docs/er.md](docs/er.md).

## Быстрый старт (SQLite)

Нужен Python 3.12+.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
copy .env.example .env
python backend/manage.py migrate
python backend/manage.py seed_events
python backend/manage.py runserver
```

`seed_events` напечатает пароль демо-пользователей (см. ниже). Сайт: http://127.0.0.1:8000/. API: http://127.0.0.1:8000/api/. Админка: http://127.0.0.1:8000/admin/.

Без `.env` (или без `DJANGO_DEBUG=1`) Django запускается с выключенным DEBUG и требует `DJANGO_SECRET_KEY`: забытая переменная не откроет отладочный сайт.

В macOS или Linux: `source .venv/bin/activate` и `cp .env.example .env`.

### Демо-пользователи

`seed_events` создаёт их один раз; повторный запуск не меняет пароли и не трогает аккаунты, зарегистрированные людьми (у демо-аккаунтов почта `@eventflow.local`).

| Логин | Роль | Что у него есть |
|---|---|---|
| `admin` | администратор (`is_staff`, суперпользователь) | управляет всем, в том числе категориями |
| `studio` | организатор | события e1–e18 с пометкой «моё» |
| `org2` | организатор | события e19–e24 |
| `anna`, `timur` | посетители | покупают билеты |

Паролей в репозитории нет:

- `studio`, `org2`, `anna`, `timur` получают пароль из `EF_DEMO_PASSWORD` (или `--demo-password`). Если он не задан и `DJANGO_DEBUG=1`, `seed_events` придумывает случайный и печатает его один раз.
- `admin` получает пароль из `EF_ADMIN_PASSWORD` (или `--admin-password`); иначе задайте его командой `python backend/manage.py changepassword admin`.
- При `DJANGO_DEBUG=0` без этих переменных аккаунты создаются без рабочего пароля.

## Запуск с PostgreSQL

1. Установите PostgreSQL 16 и создайте базу и пользователя:

   ```sql
   CREATE USER eventflow WITH PASSWORD 'ваш-пароль';
   CREATE DATABASE eventflow OWNER eventflow;
   ```

2. В `.env` укажите:

   ```
   DB_ENGINE=postgresql
   DB_NAME=eventflow
   DB_USER=eventflow
   DB_PASSWORD=ваш-пароль
   DB_HOST=localhost
   DB_PORT=5432
   ```

   Или одной строкой: `DATABASE_URL=postgres://eventflow:ваш-пароль@localhost:5432/eventflow`.

3. `python backend/manage.py migrate`, затем `python backend/manage.py seed_events`.

Драйвер — `psycopg[binary]`, он уже в `requirements.txt`.

## Запуск в Docker (PostgreSQL + приложение)

```powershell
copy .env.example .env
```

В `.env` заполните `DJANGO_SECRET_KEY` (сгенерировать: `python -c "import secrets; print(secrets.token_urlsafe(50))"`), `DB_PASSWORD` и, для входа демо-пользователями, `EF_DEMO_PASSWORD`. Затем:

```powershell
docker compose up --build
```

Сайт откроется на http://localhost:8000/. Контейнер `web` ждёт готовности PostgreSQL, применяет миграции, при `SEED_DEMO=1` загружает демо-данные в пустую базу (`seed_events --if-empty`: перезапуск не откатывает правки и проданные места) и запускает gunicorn. Данные базы хранятся в томе `pgdata`; `docker compose down -v` удаляет их.

В контейнере всегда `DJANGO_DEBUG=0`. За HTTPS-прокси задайте в `.env` `DJANGO_SECURE_COOKIES=1` и `DJANGO_BEHIND_HTTPS_PROXY=1`: compose передаёт их в контейнер.

Проверка после запуска: `docker compose ps` (у `web` статус `healthy`), затем коллекция Postman с `base_url=http://localhost:8000`.

## Переменные окружения

Все настройки — в [.env.example](.env.example); `.env` в `.gitignore`.

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `DJANGO_SECRET_KEY` | учебный ключ, только при `DEBUG=1` и в тестах | без него и без `DJANGO_DEBUG=1` запуск остановится |
| `DJANGO_DEBUG` | `0` | `1` только для разработки (так в `.env.example`) |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | через запятую |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | пусто | если сайт открывают с другого адреса |
| `DB_ENGINE` | `sqlite` | `sqlite` или `postgresql` |
| `SQLITE_PATH` | `backend/db.sqlite3` | файл SQLite |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | — | подключение к PostgreSQL |
| `DATABASE_URL` | — | вместо `DB_*` одной строкой |
| `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS` | `30`, `1` | срок жизни токенов |
| `EF_DEMO_PASSWORD`, `EF_ADMIN_PASSWORD` | пусто | пароли демо-пользователей |

## API

Базовый адрес: `/api/`. Все ответы — JSON. При `DJANGO_DEBUG=1` в браузере открывается DRF Browsable API.

### Аутентификация

| Метод и путь | Доступ | Что делает |
|---|---|---|
| `POST /api/token/` | все | `{username, password}` → `{access, refresh, user}`; логин без учёта регистра |
| `POST /api/token/refresh/` | все | `{refresh}` → новый `access` |
| `POST /api/token/verify/` | все | `{token}` → 200 или 401 |
| `GET /api/profile/` | вошедшие | текущий пользователь: `role`, `groups`, `date_joined` |
| `POST /api/auth/register/` | все | `{username, email, password, name?, role?}`; `role` — `visitor` (по умолчанию) или `organizer` |
| `POST /api/auth/login/`, `POST /api/auth/logout/`, `GET /api/auth/me/` | — | вход сайта через сессию; нужны cookie `csrftoken` и заголовок `X-CSRFToken` |

Запросы с JWT: заголовок `Authorization: Bearer <access>`.

### События

| Метод и путь | Доступ |
|---|---|
| `GET /api/events/` | все; страницы по 5 |
| `GET /api/events/{id}/` | все; находит и прошедшие события |
| `GET /api/events/{id}/tiers/` | все; тарифы события |
| `POST /api/events/` | организатор, администратор |
| `PUT /api/events/{id}/` | владелец события или администратор; все поля обязательны |
| `PATCH /api/events/{id}/` | владелец или администратор; только переданные поля |
| `DELETE /api/events/{id}/` | владелец или администратор; 409, если проданы билеты |

Тело `POST` и `PUT`:

```json
{
  "title": "Вечер джаза", "cat": "music", "date": "2026-12-20", "start": "19:00", "end": "21:30",
  "venue": "Клуб «Тест»", "address": "ул. Абая, 1", "desc": ["Первый абзац.", "Второй абзац."], "art": 2,
  "tiers": [{"id": "a", "name": "Стандарт", "price": 3000, "total": 50}]
}
```

Время окончания раньше начала означает, что событие закончится после полуночи.

Тарифы при `PUT` и `PATCH` с полем `tiers`: передайте `id` тарифа, чтобы изменить его; тариф без `id` создаётся заново, а тариф, которого нет в списке, удаляется. Удалить тариф с продажами нельзя (400), поэтому для события с проданными билетами всегда передавайте `id` существующих тарифов.

### Параметры списка `/api/events/` (ПР 9)

| Параметр | Пример | Что делает |
|---|---|---|
| `page`, `page_size` | `page=2`, `page_size=20` | страница (по умолчанию 5 записей, максимум 100) |
| `search` (или `q`) | `search=джаз` | слова ищутся в названии, площадке, организаторе и категории; регистр не важен, в том числе для кириллицы |
| `cat` (или `category`) | `cat=music,art` | категории через запятую |
| `date_from`, `date_to` | `date_from=2026-12-12` | диапазон дат начала |
| `price_min`, `price_max` | `price_max=5000` | по минимальной цене билета |
| `free` | `free=1` | только бесплатные (`free=0` — только платные) |
| `when` | `when=weekend` | `all`, `today`, `tomorrow`, `d0`…`d6`, `weekend`, `week` |
| `organizer` | `organizer=org2` | события организатора по логину |
| `mine` | `mine=1` | только мои события (нужен вход) |
| `include_past` | `include_past=1` | показать прошедшие; по умолчанию список с начала сегодняшнего дня |
| `ids` | `ids=e1,e5` | конкретные события, в том числе прошедшие |
| `ordering` | `ordering=-starts_at,min_price` | `starts_at`, `min_price`, `sold_total`, `title`, `created_at`; минус — по убыванию |
| `sort` | `sort=popular` | короткие варианты сайта: `date`, `price`, `popular` |

Сочетание параметров: `/api/events/?search=фестиваль&cat=food&date_from=2026-12-12&ordering=-starts_at&page=1`.

Неизвестное значение (`date_from=вчера`, `sort=nope`) даёт 400 с ошибкой по полю.

### Категории (ПР 8)

| Метод и путь | Доступ |
|---|---|
| `GET /api/categories/` | все; список без страниц |
| `GET /api/categories/{id}/` | все |
| `GET /api/categories/{id}/events/` | все; события категории с теми же фильтрами и страницами |
| `POST`, `PUT`, `PATCH`, `DELETE /api/categories/{id}/` | администратор; удалить категорию с событиями нельзя (409) |

В каждом событии есть вложенная категория: `"category": {"id": "music", "name": "Музыка", "color": "#6C4DF5"}`.

### Билеты

| Метод и путь | Доступ | Что делает |
|---|---|---|
| `POST /api/orders/` | вошедшие | `{event, items: [{tier, qty}], holder?, idempotency_key?, expected_total?}`; не больше 10 билетов в заказе |
| `GET /api/tickets/` | вошедшие | мои билеты |

### Формат ошибок (ПР 13)

Любая ошибка API выглядит одинаково:

```json
{"status": 400, "code": "validation_error", "detail": "Обязательное поле.", "errors": {"venue": ["Обязательное поле."]}}
```

| Код HTTP | `code` | Когда |
|---|---|---|
| 400 | `validation_error`, `invalid_credentials`, `parse_error` | неверные данные |
| 401 | `not_authenticated`, `token_not_valid` | нет входа или токен недействителен |
| 403 | `permission_denied`, `csrf_failed` | вход есть, но действие запрещено ролью или владельцем |
| 404 | `not_found` | записи или адреса нет |
| 405 | `method_not_allowed` | метод не поддерживается |
| 409 | `sold_out`, `price_changed`, `event_ended`, `protected` | конфликт с текущим состоянием (дополнительно `tier`, `left`) |
| 429 | `throttled` | слишком много попыток входа или заказов (`wait` — секунд до повтора) |

## Роли и матрица прав (ПР 12, СРСП 3)

Роли — группы Django «Организаторы» и «Посетители» (миграция `0004_roles`) и флаг `is_staff` для администратора. Собственные permission-классы: `CanPublishEvents`, `IsEventOwnerOrStaff`, `IsStaffOrReadOnly` в `backend/events/permissions.py`.

| Действие | Аноним | Посетитель | Организатор | Администратор |
|---|---|---|---|---|
| Смотреть события и категории | да | да | да | да |
| Зарегистрироваться, получить JWT | да | — | — | — |
| Купить билеты, смотреть свои билеты | 401 | да | да | да |
| Создать событие | 401 | 403 | да | да |
| Изменить или удалить своё событие | 401 | — | да | да |
| Изменить или удалить чужое событие | 401 | 403 | 403 | да |
| Создать, изменить, удалить категорию | 401 | 403 | 403 | да |
| Админка `/admin/` | вход | нет | нет | да |

Роль «администратор» нельзя выбрать при регистрации (400): её выдают в админке.

## Правила валидации (ПР 13)

- Событие заканчивается позже, чем начинается (если время окончания меньше — событие идёт после полуночи); время только в формате ЧЧ:ММ.
- От 1 до 10 тарифов; цена от 0 до 10 000 000 ₸; мест от 1 до 100 000.
- Нельзя уменьшить число мест ниже проданного и удалить тариф с продажами.
- В заказе от 1 до 10 билетов, тарифы не повторяются, событие ещё не закончилось.
- Логин и email уникальны без учёта регистра; пароль проходит стандартные проверки Django.
- Категория: `id` из латиницы, цвета `#RRGGBB`, `id` нельзя изменить после создания.

## Тесты

```powershell
cd backend
python manage.py test events
```

106 тестов на `APITestCase`: CRUD, PUT, фильтры, пагинация, JWT (без токена, с действительным, недействительным и просроченным), роли и права, формат ошибок, покупка (гонки, повторные заказы, смена цены), настройки окружения, демо-данные и прогон коллекции Postman. Ещё 14 тестов у Task Manager. Последний прогон — в [docs/test-results.txt](docs/test-results.txt), примеры настоящих ответов API — в [docs/api-examples.md](docs/api-examples.md).

## Postman

Импортируйте [docs/postman/EventFlow.postman_collection.json](docs/postman/EventFlow.postman_collection.json) и окружение [EventFlow.local.postman_environment.json](docs/postman/EventFlow.local.postman_environment.json). В окружении заполните `password` (пароль демо-пользователей) и `admin_password`, запустите `seed_events` и выполните коллекцию по порядку (Runner).

В коллекции 36 запросов от четырёх пользователей: организатор `studio`, второй организатор `org2`, посетитель `anna` и `admin`. Есть успешные сценарии (200, 201, 204) и ошибки 400, 401 (без токена и с недействительным), 403 (посетитель создаёт событие, чужое событие, категория не от администратора), 404 и 409. Полный CRUD категорий выполняет администратор. Тест `events.tests.test_postman` прогоняет ту же коллекцию на каждом запуске тестов.

## Соответствие заданиям курса

| Работа | Где сделано | Как проверить |
|---|---|---|
| ПР 1–4, СРСП 1 | `taskmanager/` | [taskmanager/README.md](taskmanager/README.md) |
| ПР 5. Предметная область и модели | `backend/events/models.py`, `admin.py`, [docs/er.md](docs/er.md) | `/admin/`, `seed_events` |
| ПР 6. CRUD | `EventViewSet`: GET, POST, PUT, PATCH, DELETE | Postman, папка 2 |
| ПР 7. DRF и сериализаторы | `serializers.py`, ViewSet'ы, Browsable API | http://127.0.0.1:8000/api/events/ |
| ПР 8. Связанные модели | `CategoryViewSet`, `/categories/{id}/events/`, `/events/{id}/tiers/`, вложенная категория | Postman, папка 3 |
| СРСП 2 | 3+ связанные модели, CRUD для событий и категорий, 24 события и 32 тарифа, коллекция Postman, ER-диаграмма | Postman, папки 2–3 |
| ПР 9. Фильтры, поиск, сортировка, страницы | `filters.py`, `pagination.py` | таблица параметров выше |
| ПР 10. Регистрация и профиль | `auth_views.py`: `create_user`, проверки, `/api/profile/` | `test_auth`, `test_course.RoleTests` |
| ПР 11. JWT | simplejwt, `/api/token/…`, владелец события `organizer` | `test_course.JwtTests` |
| ПР 12. Роли | группы, `permissions.py` | матрица прав выше, `test_course.RoleTests` |
| СРСП 3 | 5 пользователей, 3 роли, ограничения по роли и владельцу, сценарии 401, 403, 200 | Postman, тесты |
| ПР 13. Валидация и тесты | сериализаторы, ограничения в базе, `errors.py`, 106 тестов | `python manage.py test events` |
| ПР 14. PostgreSQL и окружение | `config/env.py`, `.env.example`, `psycopg` | раздел «Запуск с PostgreSQL» |
| СРСП 4 | миграции на чистой базе, [результаты тестов](docs/test-results.txt), [примеры ответов](docs/api-examples.md), Postman, [архитектура](docs/architecture.md) | `docs/` |
| ПР 15. Docker | `Dockerfile`, `compose.yaml`, `backend/entrypoint.sh` | `docker compose up --build` |

## Безопасность

- Пароли хранятся только как хеши (`create_user`, `set_password`).
- В репозитории нет `.env`, ключей и паролей; DEBUG выключен, пока его не включили явно.
- Названия категорий не могут содержать `< > & "`, а сайт принимает с сервера только простые названия и цвета `#RRGGBB`.
- CSRF включён глобально; запросы с JWT его не требуют, потому что не используют cookie.
- Ограничение частоты: вход и получение токена — 20 в минуту, заказы — 30 в минуту. Счётчик хранится в памяти процесса, поэтому при нескольких воркерах gunicorn лимит фактически во столько же раз выше; для рабочей среды нужен общий кеш (Redis или база).
- При `DJANGO_DEBUG=0` обязателен свой `DJANGO_SECRET_KEY`, ошибки отдаются JSON без трассировки.
