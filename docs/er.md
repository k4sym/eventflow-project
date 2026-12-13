# ER-диаграмма EventFlow

GitHub и VS Code показывают схему ниже как картинку (Mermaid).

```mermaid
erDiagram
    USER ||--o{ EVENT : "организует (organizer)"
    USER ||--o{ ORDER : "покупает"
    USER }o--o{ GROUP : "роль"
    CATEGORY ||--o{ EVENT : "содержит"
    EVENT ||--|{ TICKET_TIER : "продаёт тарифы"
    EVENT ||--o{ ORDER : "по событию"
    ORDER ||--|{ TICKET : "включает"
    TICKET_TIER ||--o{ TICKET : "выписан по тарифу"

    USER {
        int id PK
        string username UK "без учёта регистра"
        string email
        string password "хеш PBKDF2"
        bool is_staff "администратор"
    }
    GROUP {
        int id PK
        string name UK "Организаторы / Посетители"
    }
    CATEGORY {
        string slug PK "music, art, ..."
        string name
        string color "#RRGGBB"
        string soft "#RRGGBB"
        string lead
        int sort
    }
    EVENT {
        int id PK
        string slug UK "e1, e2, ... в API это id"
        string title "до 90 символов"
        string category_id FK "PROTECT"
        datetime starts_at
        datetime ends_at "позже starts_at"
        string venue
        string address
        text description
        int organizer_id FK "SET_NULL, владелец"
        string organizer_name
        string photo
        int art "узор 0-3 без фото"
        string search_text "для поиска без учёта регистра"
        datetime created_at
    }
    TICKET_TIER {
        int id PK
        int event_id FK "CASCADE"
        string code "a, b, ... уникален внутри события"
        string name
        int price "0 - бесплатно"
        int capacity "от 1"
        int sold "не больше capacity"
        int position
    }
    ORDER {
        int id PK
        int user_id FK "PROTECT"
        int event_id FK "PROTECT"
        string holder_name
        string holder_email
        int total
        string idempotency_key "уникален для пользователя"
        datetime created_at
    }
    TICKET {
        int id PK
        int order_id FK "CASCADE"
        int tier_id FK "PROTECT"
        string code UK "EF-XXXX-NN"
        int price "цена на момент покупки"
        string tier_name
    }
```

## Связи и почему так

| Связь | Тип | При удалении | Зачем |
|---|---|---|---|
| Category → Event | один ко многим | PROTECT | нельзя удалить категорию, в которой есть события (API отвечает 409) |
| User → Event (organizer) | один ко многим | SET_NULL | событие остаётся на афише, даже если аккаунт удалён |
| Event → TicketTier | один ко многим | CASCADE | тарифы не живут без события |
| TicketTier → Ticket | один ко многим | PROTECT | событие с проданными билетами удалить нельзя (409) |
| User → Order, Event → Order | один ко многим | PROTECT | заказы — финансовая история, их не удаляют вместе с пользователем или событием |
| Order → Ticket | один ко многим | CASCADE | билеты принадлежат заказу |
| User ↔ Group | многие ко многим | — | роли через стандартные группы Django |

## Ограничения в базе

- `ends_at > starts_at` — `CheckConstraint`.
- `sold <= capacity` и `capacity >= 1` — `CheckConstraint`; покупка увеличивает `sold` одним условным `UPDATE`, поэтому два покупателя не продадут больше мест, чем есть.
- `(event, code)` у тарифа уникальна.
- `(user, idempotency_key)` у заказа уникальна, если ключ задан: повтор того же запроса не создаёт второй заказ.
