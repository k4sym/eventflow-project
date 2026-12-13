# Примеры запросов и ответов API

Ответы получены настоящими запросами к API на демо-данных (`seed_events`) скриптом в тестовой базе.
Длинные списки сокращены до двух элементов, токены обрезаны. Даты зависят от дня запуска.

# Аутентификация (ПР 10–11)

## Получить JWT

```http
POST /api/token/
```

```json
{"username": "studio", "password": "…"}
```

Ответ: **200**

```json
{
  "refresh": "eyJhbGciOiJIUzI1NiIsInR5…",
  "access": "eyJhbGciOiJIUzI1NiIsInR5…",
  "user": {
    "id": 1,
    "username": "studio",
    "name": "Студия «Степь»",
    "email": "studio@eventflow.local",
    "role": "organizer"
  }
}
```

## Профиль по токену

```http
GET /api/profile/
```

Ответ: **200**

```json
{
  "id": 1,
  "username": "studio",
  "name": "Студия «Степь»",
  "email": "studio@eventflow.local",
  "role": "organizer",
  "groups": [
    "Организаторы"
  ],
  "date_joined": "2026-12-11T17:57:44.945658Z"
}
```

## Профиль без токена

```http
GET /api/profile/
```

Ответ: **401**

```json
{
  "status": 401,
  "code": "not_authenticated",
  "detail": "Учетные данные не были предоставлены."
}
```

## Недействительный токен

```http
GET /api/profile/
Authorization: Bearer invalid.token.value
```

Ответ: **401**

```json
{
  "status": 401,
  "code": "token_not_valid",
  "detail": "Данный токен недействителен для любого типа токена"
}
```

## Регистрация: повтор логина

```http
POST /api/auth/register/
```

```json
{
  "username": "Anna",
  "email": "new@example.com",
  "password": "Very-long-pass-1"
}
```

Ответ: **400**

```json
{
  "status": 400,
  "code": "validation_error",
  "detail": "Это имя уже занято",
  "errors": {
    "username": [
      "Это имя уже занято"
    ]
  }
}
```

## Регистрация с ролью администратора

```http
POST /api/auth/register/
```

```json
{
  "username": "sneaky",
  "email": "sneaky@example.com",
  "password": "Very-long-pass-1",
  "role": "admin"
}
```

Ответ: **400**

```json
{
  "status": 400,
  "code": "validation_error",
  "detail": "Роль: visitor или organizer",
  "errors": {
    "role": [
      "Роль: visitor или organizer"
    ]
  }
}
```

# Список событий (ПР 9)

## Первая страница (по 5)

```http
GET /api/events/?include_past=1
```

Ответ: **200**

```json
{
  "count": 24,
  "next": "http://testserver/api/events/?include_past=1&page=2",
  "previous": null,
  "results": [
    {
      "id": "e8",
      "cat": "art",
      "category": {
        "id": "art",
        "name": "Искусство",
        "color": "#F2416B"
      },
      "date": "2026-12-11",
      "start": "13:00",
      "end": "16:00",
      "title": "Мастер-класс по шелкографии",
      "venue": "Мастерская «Оттиск»",
      "address": "ул. Байтурсынова, 51",
      "organizer": "Мастерская «Оттиск»",
      "mine": false,
      "photo": "img/ev-e8.jpg",
      "art": null,
      "desc": [
        "За три часа напечатаете собственный шоппер или футболку: от эскиза и трафарета до готового оттиска.",
        "Все материалы включены. Опыт не нужен, фартуки дадим."
      ],
      "tiers": [
        {
          "id": "a",
          "name": "Участие с материалами",
          "price": 9000,
          "total": 12,
          "sold": 9,
          "left": 3
        }
      ],
      "min_price": 9000,
      "sold_total": 9,
      "starts_at": "2026-12-11T13:00:00+05:00",
      "ends_at": "2026-12-11T16:00:00+05:00"
    },
    {
      "id": "e6",
      "cat": "tech",
      "category": {
        "id": "tech",
        "name": "IT",
        "color": "#1C8FE8"
      },
      "date": "2026-12-11",
      "start": "18:00",
      "end": "21:00",
      "title": "Frontend-митап: дизайн-системы в продакшене",
      "venue": "Коворкинг «Орбита»",
      "address": "ул. Сатпаева, 30а",
      "organizer": "Almaty Frontend",
      "mine": false,
      "photo": "img/tech.jpg",
      "art": null,
      "desc": [
        "Три доклада о том, как команды поддерживают дизайн-систему, когда продукт растёт: токены, ревью компонентов и миграции.",
        "Пицца и нетворкинг после докладов. Запись выложим в канал сообщества."
      ],
      "tiers": [
        {
          "id": "a",
          "name": "Слушатель",
          "price": 0,
          "total": 150,
          "sold": 139,
          "left": 11
        }
      ],
      "min_price": 0,
      "sold_total": 139,
      "starts_at": "2026-12-11T18:00:00+05:00",
      "ends_at": "2026-12-11T21:00:00+05:00"
    },
    "… ещё 3"
  ]
}
```

## Фильтры, поиск и сортировка вместе

```http
GET /api/events/?search=фестиваль&cat=food,music&price_max=20000&ordering=-starts_at
```

Ответ: **200**

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "e12",
      "cat": "food",
      "category": {
        "id": "food",
        "name": "Еда",
        "color": "#E2A800"
      },
      "date": "2026-12-12",
      "start": "12:00",
      "end": "22:00",
      "title": "Фестиваль уличной еды",
      "venue": "Парк «Арман»",
      "address": "ул. Розыбакиева, 75",
      "organizer": "Street Food Almaty",
      "mine": false,
      "photo": "img/ev-e12.jpg",
      "art": null,
      "desc": [
        "Сорок фудтраков, локальные пекарни, кофе и лимонады. Детская зона и живая музыка с шести вечера.",
        "Вход свободный, регистрация нужна, чтобы получить карту фестиваля и купоны партнёров."
      ],
      "tiers": [
        {
          "id": "a",
          "name": "Свободный вход",
          "price": 0,
          "total": 3000,
          "sold": 1240,
          "left": 1760
        }
      ],
      "min_price": 0,
      "sold_total": 1240,
      "starts_at": "2026-12-12T12:00:00+05:00",
      "ends_at": "2026-12-12T22:00:00+05:00"
    }
  ]
}
```

## Неверный параметр

```http
GET /api/events/?date_from=вчера
```

Ответ: **400**

```json
{
  "status": 400,
  "code": "validation_error",
  "detail": "Введите правильную дату.",
  "errors": {
    "date_from": [
      "Введите правильную дату."
    ]
  }
}
```

# CRUD событий (ПР 6–7)

## Создать событие (организатор)

```http
POST /api/events/
```

```json
{
  "title": "Вечер джаза",
  "cat": "music",
  "date": "2026-12-15",
  "start": "19:00",
  "end": "21:30",
  "venue": "Клуб «Тест»",
  "address": "ул. Абая, 1",
  "desc": [
    "Первый абзац."
  ],
  "art": 2,
  "tiers": [
    {
      "name": "Стандарт",
      "price": 3000,
      "total": 50
    },
    {
      "name": "VIP",
      "price": 9000,
      "total": 10
    }
  ]
}
```

Ответ: **201**

```json
{
  "id": "c629a988571",
  "cat": "music",
  "category": {
    "id": "music",
    "name": "Музыка",
    "color": "#6C4DF5"
  },
  "date": "2026-12-15",
  "start": "19:00",
  "end": "21:30",
  "title": "Вечер джаза",
  "venue": "Клуб «Тест»",
  "address": "ул. Абая, 1",
  "organizer": "Студия «Степь»",
  "mine": true,
  "photo": null,
  "art": 2,
  "desc": [
    "Первый абзац."
  ],
  "tiers": [
    {
      "id": "t0",
      "name": "Стандарт",
      "price": 3000,
      "total": 50,
      "sold": 0,
      "left": 50
    },
    {
      "id": "t1",
      "name": "VIP",
      "price": 9000,
      "total": 10,
      "sold": 0,
      "left": 10
    }
  ],
  "min_price": 3000,
  "sold_total": 0,
  "starts_at": "2026-12-15T19:00:00+05:00",
  "ends_at": "2026-12-15T21:30:00+05:00"
}
```

## Заменить событие (PUT)

Тариф с id сохраняется и меняется; тариф VIP не передан и без продаж, поэтому удаляется.

```http
PUT /api/events/c629a988571/
```

```json
{
  "title": "Вечер джаза (обновлено)",
  "cat": "music",
  "date": "2026-12-15",
  "start": "19:00",
  "end": "21:30",
  "venue": "Клуб «Тест»",
  "address": "ул. Абая, 1",
  "desc": [
    "Первый абзац."
  ],
  "art": 2,
  "tiers": [
    {
      "id": "t0",
      "name": "Стандарт",
      "price": 3500,
      "total": 60
    }
  ]
}
```

Ответ: **200**

```json
{
  "id": "c629a988571",
  "cat": "music",
  "category": {
    "id": "music",
    "name": "Музыка",
    "color": "#6C4DF5"
  },
  "date": "2026-12-15",
  "start": "19:00",
  "end": "21:30",
  "title": "Вечер джаза (обновлено)",
  "venue": "Клуб «Тест»",
  "address": "ул. Абая, 1",
  "organizer": "Студия «Степь»",
  "mine": true,
  "photo": null,
  "art": 2,
  "desc": [
    "Первый абзац."
  ],
  "tiers": [
    {
      "id": "t0",
      "name": "Стандарт",
      "price": 3500,
      "total": 60,
      "sold": 0,
      "left": 60
    }
  ],
  "min_price": 3500,
  "sold_total": 0,
  "starts_at": "2026-12-15T19:00:00+05:00",
  "ends_at": "2026-12-15T21:30:00+05:00"
}
```

## Изменить поле (PATCH)

```http
PATCH /api/events/c629a988571/
```

```json
{
  "venue": "Клуб «Тест», зал 2"
}
```

Ответ: **200**

```json
{
  "id": "c629a988571",
  "cat": "music",
  "category": {
    "id": "music",
    "name": "Музыка",
    "color": "#6C4DF5"
  },
  "date": "2026-12-15",
  "start": "19:00",
  "end": "21:30",
  "title": "Вечер джаза (обновлено)",
  "venue": "Клуб «Тест», зал 2",
  "address": "ул. Абая, 1",
  "organizer": "Студия «Степь»",
  "mine": true,
  "photo": null,
  "art": 2,
  "desc": [
    "Первый абзац."
  ],
  "tiers": [
    {
      "id": "t0",
      "name": "Стандарт",
      "price": 3500,
      "total": 60,
      "sold": 0,
      "left": 60
    }
  ],
  "min_price": 3500,
  "sold_total": 0,
  "starts_at": "2026-12-15T19:00:00+05:00",
  "ends_at": "2026-12-15T21:30:00+05:00"
}
```

## Неверные данные

```http
POST /api/events/
```

```json
{
  "title": "Вечер джаза",
  "cat": "music",
  "date": "2026-12-15",
  "start": "19:00",
  "end": "25:00",
  "venue": "Клуб «Тест»",
  "address": "ул. Абая, 1",
  "desc": [
    "Первый абзац."
  ],
  "art": 2,
  "tiers": []
}
```

Ответ: **400**

```json
{
  "status": 400,
  "code": "validation_error",
  "detail": "Неправильный формат времени. Используйте один из этих форматов: hh:mm.",
  "errors": {
    "end": [
      "Неправильный формат времени. Используйте один из этих форматов: hh:mm."
    ],
    "tiers": {
      "non_field_errors": [
        "Ensure this field has at least 1 elements."
      ]
    }
  }
}
```

## Нет такого события

```http
GET /api/events/nope/
```

Ответ: **404**

```json
{
  "status": 404,
  "code": "not_found",
  "detail": "No Event matches the given query."
}
```

# Связанные данные (ПР 8)

## Тарифы события

```http
GET /api/events/c629a988571/tiers/
```

Ответ: **200**

```json
[
  {
    "id": "t0",
    "name": "Стандарт",
    "price": 3500,
    "total": 60,
    "sold": 0,
    "left": 60
  }
]
```

## События категории

```http
GET /api/categories/art/events/?page_size=2
```

Ответ: **200**

```json
{
  "count": 4,
  "next": "http://testserver/api/categories/art/events/?page=2&page_size=2",
  "previous": null,
  "results": [
    {
      "id": "e8",
      "cat": "art",
      "category": {
        "id": "art",
        "name": "Искусство",
        "color": "#F2416B"
      },
      "date": "2026-12-11",
      "start": "13:00",
      "end": "16:00",
      "title": "Мастер-класс по шелкографии",
      "venue": "Мастерская «Оттиск»",
      "address": "ул. Байтурсынова, 51",
      "organizer": "Мастерская «Оттиск»",
      "mine": false,
      "photo": "img/ev-e8.jpg",
      "art": null,
      "desc": [
        "За три часа напечатаете собственный шоппер или футболку: от эскиза и трафарета до готового оттиска.",
        "Все материалы включены. Опыт не нужен, фартуки дадим."
      ],
      "tiers": [
        {
          "id": "a",
          "name": "Участие с материалами",
          "price": 9000,
          "total": 12,
          "sold": 9,
          "left": 3
        }
      ],
      "min_price": 9000,
      "sold_total": 9,
      "starts_at": "2026-12-11T13:00:00+05:00",
      "ends_at": "2026-12-11T16:00:00+05:00"
    },
    {
      "id": "e3",
      "cat": "art",
      "category": {
        "id": "art",
        "name": "Искусство",
        "color": "#F2416B"
      },
      "date": "2026-12-11",
      "start": "19:00",
      "end": "23:30",
      "title": "Ночь в галерее: новая казахстанская графика",
      "venue": "Галерея «Квадрат»",
      "address": "ул. Жибек Жолы, 64",
      "organizer": "Галерея «Квадрат»",
      "mine": false,
      "photo": "img/art.jpg",
      "art": null,
      "desc": [
        "Двадцать молодых художников, офорт, линогравюра и цифровая графика. Авторы весь вечер в зале и рассказывают о своих работах.",
        "В 21:00 короткая экскурсия с куратором. Часть работ можно купить прямо на выставке."
      ],
      "tiers": [
        {
          "id": "a",
          "name": "Входной билет",
          "price": 3000,
          "total": 200,
          "sold": 94,
          "left": 106
        }
      ],
      "min_price": 3000,
      "sold_total": 94,
      "starts_at": "2026-12-11T19:00:00+05:00",
      "ends_at": "2026-12-11T23:30:00+05:00"
    }
  ]
}
```

## Ссылка на несуществующую категорию

```http
POST /api/events/
```

```json
{
  "title": "Вечер джаза",
  "cat": "opera",
  "date": "2026-12-15",
  "start": "19:00",
  "end": "21:30",
  "venue": "Клуб «Тест»",
  "address": "ул. Абая, 1",
  "desc": [
    "Первый абзац."
  ],
  "art": 2,
  "tiers": [
    {
      "name": "Стандарт",
      "price": 3000,
      "total": 50
    },
    {
      "name": "VIP",
      "price": 9000,
      "total": 10
    }
  ]
}
```

Ответ: **400**

```json
{
  "status": 400,
  "code": "validation_error",
  "detail": "Объект с slug=opera не существует.",
  "errors": {
    "cat": [
      "Объект с slug=opera не существует."
    ]
  }
}
```

# Роли и права (ПР 12, СРСП 3)

## Посетитель создаёт событие

```http
POST /api/events/
```

```json
{
  "title": "Вечер джаза",
  "cat": "music",
  "date": "2026-12-15",
  "start": "19:00",
  "end": "21:30",
  "venue": "Клуб «Тест»",
  "address": "ул. Абая, 1",
  "desc": [
    "Первый абзац."
  ],
  "art": 2,
  "tiers": [
    {
      "name": "Стандарт",
      "price": 3000,
      "total": 50
    },
    {
      "name": "VIP",
      "price": 9000,
      "total": 10
    }
  ]
}
```

Ответ: **403**

```json
{
  "status": 403,
  "code": "permission_denied",
  "detail": "Создавать и изменять события могут только организаторы"
}
```

## Другой организатор меняет чужое событие

```http
PATCH /api/events/c629a988571/
```

```json
{
  "title": "Чужая правка"
}
```

Ответ: **403**

```json
{
  "status": 403,
  "code": "permission_denied",
  "detail": "Изменять событие может только его организатор или администратор"
}
```

## Организатор создаёт категорию

```http
POST /api/categories/
```

```json
{
  "id": "kids",
  "name": "Детям",
  "color": "#22AA55",
  "soft": "#DDF5E6",
  "lead": ""
}
```

Ответ: **403**

```json
{
  "status": 403,
  "code": "permission_denied",
  "detail": "Изменять категории может только администратор"
}
```

## Администратор создаёт категорию

```http
POST /api/categories/
```

```json
{
  "id": "kids",
  "name": "Детям",
  "color": "#22AA55",
  "soft": "#DDF5E6",
  "lead": "Для всей семьи"
}
```

Ответ: **201**

```json
{
  "id": "kids",
  "name": "Детям",
  "color": "#22AA55",
  "soft": "#DDF5E6",
  "lead": "Для всей семьи",
  "sort": 0,
  "events_count": 0
}
```

# Билеты и бизнес-правила (ПР 13)

## Купить билеты (посетитель)

```http
POST /api/orders/
```

```json
{
  "event": "c629a988571",
  "items": [
    {
      "tier": "t0",
      "qty": 2
    }
  ],
  "idempotency_key": "demo-order-1"
}
```

Ответ: **201**

```json
{
  "order": {
    "id": 1,
    "total": 7000,
    "created_at": "2026-12-11T17:57:45.229830Z"
  },
  "tickets": [
    {
      "id": "1",
      "code": "EF-SPX3-97",
      "eventId": "c629a988571",
      "tierName": "Стандарт",
      "price": 3500,
      "holder": "Анна Ким",
      "email": "anna@eventflow.local",
      "createdAt": 1797011865230
    },
    {
      "id": "2",
      "code": "EF-LMUJ-39",
      "eventId": "c629a988571",
      "tierName": "Стандарт",
      "price": 3500,
      "holder": "Анна Ким",
      "email": "anna@eventflow.local",
      "createdAt": 1797011865230
    }
  ],
  "event": {
    "id": "c629a988571",
    "cat": "music",
    "category": {
      "id": "music",
      "name": "Музыка",
      "color": "#6C4DF5"
    },
    "date": "2026-12-15",
    "start": "19:00",
    "end": "21:30",
    "title": "Вечер джаза (обновлено)",
    "venue": "Клуб «Тест», зал 2",
    "address": "ул. Абая, 1",
    "organizer": "Студия «Степь»",
    "mine": false,
    "photo": null,
    "art": 2,
    "desc": [
      "Первый абзац."
    ],
    "tiers": [
      {
        "id": "t0",
        "name": "Стандарт",
        "price": 3500,
        "total": 60,
        "sold": 2,
        "left": 58
      }
    ],
    "min_price": 3500,
    "sold_total": 2,
    "starts_at": "2026-12-15T19:00:00+05:00",
    "ends_at": "2026-12-15T21:30:00+05:00"
  }
}
```

## Больше 10 билетов в заказе

```http
POST /api/orders/
```

```json
{
  "event": "c629a988571",
  "items": [
    {
      "tier": "t0",
      "qty": 11
    }
  ]
}
```

Ответ: **400**

```json
{
  "status": 400,
  "code": "validation_error",
  "detail": "Убедитесь, что это значение меньше либо равно 10.",
  "errors": {
    "items": {
      "0": {
        "qty": [
          "Убедитесь, что это значение меньше либо равно 10."
        ]
      }
    }
  }
}
```

## Удалить событие с проданными билетами

```http
DELETE /api/events/c629a988571/
```

Ответ: **409**

```json
{
  "status": 409,
  "code": "protected",
  "detail": "У события есть проданные билеты"
}
```
