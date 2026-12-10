# API_CONTRACT (v0.2)

Договорённость между фронтендом (Павел, `frontend-v2/`) и бэкендом (Коля, `backend-v2/`). Типы фронтенда лежат в `frontend-v2/lib/types.ts` и должны совпадать с этим файлом. Любое изменение сначала вносится сюда, потом в код.

**Статус:** v0.2 — бэкенд реализован и покрыт тестами (`backend-v2/tests`). Всё из v0.1 сохранено без изменений; новое помечено **[v0.2]** и добавлено только необязательными полями, так что текущий фронтенд на моках ничего не ломает.

Общие правила:
- Формат JSON, кодировка UTF-8, поля в `camelCase`.
- Ошибки: `{ "error": "код", "message": "текст для показа", "detail": "тот же текст" }` и HTTP-статус. `detail` — для совместимости с форматом старого `backend/`, его читает `frontend-v2/lib/api.ts`. Ошибки проверки полей (422) дополнительно несут `"fields": { "ключ_поля": "текст" }` — ключи те же, что у полей мастера.
- Деньги: фронтенд получает готовую строку `priceLabel` для показа и число `price` там, где нужен расчёт.
- Время — ISO 8601 с часовым поясом Москвы (`2026-12-07T14:20:00+03:00`). Готовые подписи (`whenLabel`) тоже отдаются, ими можно не пользоваться.
- Юридические пункты отчёта несут `legalChecked: false`, пока их не проверил юрист (база знаний — черновик).

## Ответы на открытые вопросы v0.1

1. **Авторизация — httpOnly cookie** `kadastrio_session` (JWT), ставится на `POST /api/auth/login` и `/register`. Имя отличается от cookie старого приложения (`session`), чтобы на localhost они не выкидывали друг друга. Браузерные запросы — с `credentials: "include"` (или через прокси Next, см. «Подключение»). Серверные компоненты должны пробрасывать cookie сами.
2. **Дельты и проценты считает бэкенд**: текущий период против предыдущего такой же длины. Формат: `"↑ 38%"`, `"↓ 5%"`, `"0%"`; если в прошлом периоде был ноль — `"+N"`.
3. **Координаты есть**: `lat`/`lng` в `PropertyObject` и `PublicListing` (`null`, пока адрес не геокодирован или не найден). Формат — десятичные градусы WGS84, как в Leaflet.
4. **Отчёт отдаётся всегда и сразу**: балл, подводные камни и улучшения считаются правилами за миллисекунды. Медленные части (окружение из OSM, тексты ИИ) считаются в фоне после сохранения; пока их нет, отчёт показывает шаблонные тексты и состояние в полях `aiStatus` / `locationStatus`. Опрашивать `GET /report` раз в 3–5 секунд, пока `aiStatus === "pending"` или `locationStatus === "pending"`.
5. **Публичную страницу строит бэкенд из полей мастера**, отдельный редактор не нужен. Страница доступна только у опубликованных объектов (`status: "published"`), см. `POST /api/objects/{id}/publish`.
6. **Да**: `createdAt` в ISO, подпись фронтенд делает сам (`whenLabel` тоже приходит — как в моках).
7. **Источник заявки ставит фронтенд** в теле заявки: `source: "page" | "telegram" | "social" | "link"` (по умолчанию `page`). Предложение: брать из `?src=` в ссылке на публичную страницу, тогда «Ссылка для Telegram» = `/o/{id}?src=telegram`.

## Типы

```ts
type PropertyType  = "private" | "commercial" | "investment";
type ObjectStatus  = "published" | "review" | "draft";

interface PropertyObject {
  id: string;
  title: string;          // «Офис 120 м², Тверская 18»
  shortTitle: string;     // «Офис, Тверская 18»
  place: string;          // город или регион
  priceLabel: string;     // «18,5 млн ₽», «черновик», «цена не указана»
  type: PropertyType;
  readiness: number;      // 0–100, считает бэкенд по правилам (тот же балл, что в отчёте)
  status: ObjectStatus;
  leads: number | null;   // null у черновика
  lat?: number | null;    // [v0.2]
  lng?: number | null;    // [v0.2]
  createdAt?: string;     // [v0.2] ISO
  updatedAt?: string;     // [v0.2] ISO
  values?: Record<string, string | boolean>;   // [v0.2] поля мастера — для правки и страницы объекта
  photos?: string[];      // [v0.2] абсолютные ссылки на миниатюры (GET /api/photos/{id}), можно ставить в <img src>
}

interface Dashboard {
  objectsInWork: number;  objectsDelta: string;
  leadsWeek: number;      leadsDelta: string;     // заявки за выбранный период
  avgReadiness: number;   gapsCount: number;      // gapsCount — объекты с баллом 40–79
  views: number;          viewsDelta: string;
  leadsByDay: { labels: string[]; values: number[]; hotIndex: number };  // последние 14 дней по датам (МСК), hotIndex — сегодня (последний столбец)
  sources: { label: string; share: number; color: string }[];          // share в %, сумма = 100
  sourcesTotal: number;
  newLeads: number;       // заявки со статусом new (за всё время) — значок в меню
}

interface CurrentUser {
  name: string; firstName: string; initials: string; role: string; plan: string;
  email?: string;         // [v0.2]
}
```

```ts
interface Report {
  objectId: string;
  summary: string;
  advantages: { title: string; text: string; source?: string }[];
  pitfalls: {
    severity: "bad" | "warn"; badge: string;
    title: string; text: string;
    how?: string; source?: string;
    legalChecked?: boolean;        // есть только у юридических пунктов; пока везде false
  }[];
  improvements: { points: number; title: string; text: string }[];   // по убыванию points
  texts: { key: string; label: string; body: string }[];             // a — объявление, b — для инвестора/покупателя, c — пост
  scoreBreakdown: { label: string; got: number; max: number }[];     // данные 20, документы 25, фото 15, юр. чистота 20, локация 20
  location: { walkability: string; floatTitle: string; floatSub: string; pills: string[] };
  readiness?: number;              // [v0.2] сумма scoreBreakdown
  aiStatus?: "none" | "pending" | "ready" | "failed";   // [v0.2] тексты ИИ; не ready — в texts шаблоны
  locationStatus?: "none" | "pending" | "ok" | "not_found" | "failed";  // [v0.2]
  disclaimer?: string;             // [v0.2] «Это не юридическая консультация…» — показать под отчётом
  generatedAt?: string;            // [v0.2]
}
```

```ts
interface PublicListing {           // то, что видит покупатель без входа
  objectId: string;
  chips: { label: string; tone: "info" | "ok" | "acc" | "warn" }[];
  headline: string; address: string;
  facts: { value: string; label: string }[];
  about: string; advantages: string[]; mustKnow: string[];
  price: number; priceLabel: string; pricePerUnit: string;   // pricePerUnit может быть "" без площади
  pins: { label: string; left: number; top: number; good: boolean }[];  // схема в %: объект в центре, вокруг реальные места по направлению
  chat: { greeting: string; quick: { question: string; answer: string }[] };
  lat?: number | null; lng?: number | null;   // [v0.2] для настоящей карты Leaflet
  disclaimer?: string;                        // [v0.2]
  photos?: string[];                          // [v0.2] ссылки на фото объекта
}

interface LeadInput {               // тело заявки с публичной страницы
  name: string; contact: string;    // контакт: телефон или @ник Telegram
  role: "Покупатель" | "Инвестор" | "Агент";
  consent: true;                    // без согласия — 400 consent_required (152-ФЗ)
  source?: "page" | "telegram" | "social" | "link";   // [v0.2]
  website?: string;                 // [v0.2] скрытое поле-ловушка для ботов: в форме не показывать и не заполнять
}
```

```ts
type LeadStatus = "new" | "work" | "closed";

interface LeadRow {
  id: string; name: string; contact: string;   // contact нормализован: «+7 (916) 123-45-67» или «@nick»
  role: "Покупатель" | "Инвестор" | "Агент";
  objectId: string;
  whenLabel: string;
  status: LeadStatus;
  createdAt: string;                // [v0.2] ISO
  source: "page" | "telegram" | "social" | "link";   // [v0.2]
}

interface ChatQuestion { text: string; count: number }
```

```ts
// [v0.2] Мастер
type FieldValue = string | boolean;
interface ObjectInput {             // тело POST /api/objects и PATCH /api/objects/{id}
  type: PropertyType;
  values: Record<string, FieldValue>;   // ключи — FieldDef.key из lib/wizard-config.ts
  step: number;                         // шаг мастера для «Продолжить»
  status: "draft" | "review" | "published";   // draft — без проверки полей; иначе все поля проверяются (422 с fields).
                                              // published оставляет опубликованный объект опубликованным; новый публикуется только через /publish
  photos?: string[];   // не передано — фото не меняются; иначе итоговый список по порядку: ссылки на уже
                       // загруженные (из PropertyObject.photos) и новые миниатюры data:image/jpeg;base64,... (до 12, до 800 КБ)
}
interface ObjectForm extends ObjectInput { id: string; status: ObjectStatus }

// [v0.2] Telegram
interface TelegramStatus {
  botConfigured: boolean;   // false — в backend-v2/.env нет токена бота, кнопку «Подключить» показывать неактивной
  connected: boolean;
  botUsername: string | null;   // «@kadastrio_bot»
  tgUsername: string | null;    // ник владельца, если Telegram его отдал
  linkedAt: string | null;
}

// [v0.2] Чат
interface ChatResponse { answer: string; answeredBy: "quick" | "llm" | "fallback" }

// [v0.3] Помощь при вводе
interface AddressSuggestion {
  value: string;              // адрес целиком, как показать и сохранить
  lat: number | null; lng: number | null;
  exact: boolean;             // найден дом, а не улица или город
  cadastral: string | null;   // кадастровый номер дома/квартиры, если источник знает (DaData)
  source: string;             // «DaData» или «OpenStreetMap»
}
interface CadastreLookup {
  found: boolean;
  source: string | null;      // «НСПД (Росреестр)» или «DaData (только адрес)»
  message: string | null;     // причина, если не найдено или Росреестр недоступен (нужен российский IP)
  data: { cadastral, address, areaM2, purpose, objectType, category, landCategory, cadastralCost, floors, yearBuilt, status, lat, lng } | null;
}
```

**Скрытые поля мастера [v0.3]** — фронтенд кладёт их в `values`, в форме они не показываются:
`lat`, `lng` (координаты выбранной подсказки адреса — тогда сервер не геокодирует адрес сам),
`egrnArea`, `egrnAddress`, `egrnPurpose`, `egrnCost`, `egrnSource` (данные ЕГРН, подставленные кнопкой «Подставить»;
отчёт сверяет с ними площадь из карточки).

## Эндпоинты

Все пути с префиксом `/api`, бэкенд на `http://localhost:8001`. 🔒 — нужна сессия (иначе 401).

| Метод и путь | Тело → ответ | Где используется |
|---|---|---|
| `POST /api/auth/login` | `{ email, password }` → `CurrentUser` + cookie; 401 `invalid_credentials` | вход |
| `POST /api/auth/register` **[v0.2]** | `{ name, email, password (≥8), role?: "собственник" \| "агент" }` → 201 `CurrentUser` + cookie; 409 `email_taken`. Вместо `name` принимается `display_name` | регистрация собственника |
| `POST /api/auth/logout` **[v0.2]** | → 204 | выход |
| `GET /api/me` 🔒 | `CurrentUser` | боковое меню, приветствие |
| `GET /api/auth/me` 🔒 **[v0.2]** | `CurrentUser` + `display_name` — совместимость с форматом старого `backend/` | |
| `GET /api/objects` 🔒 | `PropertyObject[]` (свежие сверху) | «Мои объекты» |
| `POST /api/objects` 🔒 **[v0.2]** | `ObjectInput` → 201 `PropertyObject`; 422 с `fields` | мастер: «Сохранить черновик» / «Сохранить» |
| `GET /api/objects/{id}` 🔒 | `PropertyObject` или 404 | шапка отчёта |
| `GET /api/objects/{id}/form` 🔒 **[v0.2]** | `ObjectForm` | мастер: `/new?draft={id}` |
| `PATCH /api/objects/{id}` 🔒 **[v0.2]** | `ObjectInput` → `PropertyObject`. Опубликованный объект остаётся опубликованным | мастер: правка |
| `POST /api/objects/{id}/publish` 🔒 **[v0.2]** | → `PropertyObject`; 422, если карточка с ошибками | кнопка «Опубликовать» (в интерфейсе пока нет) |
| `POST /api/objects/{id}/unpublish` 🔒 **[v0.2]** | → `PropertyObject` (статус `review`) | «Снять с публикации» |
| `DELETE /api/objects/{id}` 🔒 **[v0.2]** | → 204. Мягкое удаление: объект, его заявки и страница скрыты | удаление |
| `POST /api/objects/{id}/restore` 🔒 **[v0.2]** | → `PropertyObject` | кнопка «Отменить» после удаления |
| `GET /api/photos/{id}` **[v0.2]** | картинка (без входа, ссылка неугадываемая) | `<img src>` |
| `GET /api/objects/{id}/report` 🔒 | `Report` (есть всегда) | «Отчёт» |
| `POST /api/objects/{id}/report/regenerate` 🔒 **[v0.2]** | → `Report` с `aiStatus: "pending"` | «Написать другой вариант» |
| `GET /api/dashboard?period=7d\|30d\|3m` 🔒 | `Dashboard` | карточки, столбцы, источники |
| `GET /api/public/objects/{id}` | `PublicListing` или 404 (не опубликован) | публичная страница `/o/{id}` |
| `POST /api/public/objects/{id}/view` **[v0.2]** | → 204. Вызывать один раз с клиента при открытии страницы (не из серверного рендера) | счётчик просмотров |
| `POST /api/public/objects/{id}/leads` | `LeadInput` → 201 `{ id, status }`; 400 `consent_required`; 422 с `fields`; 429 — не больше 5 заявок за 10 мин с адреса | форма заявки |
| `POST /api/public/objects/{id}/chat` | `{ message }` (1–500 символов) → `ChatResponse`; 429 — не больше 20 вопросов за 10 мин | чат на странице |
| `GET /api/leads` 🔒 | `LeadRow[]` (свежие сверху) | «Заявки» |
| `PATCH /api/leads/{id}` 🔒 | `{ status: LeadStatus }` → `LeadRow` | смена статуса |
| `GET /api/leads/questions` 🔒 | `ChatQuestion[]` (топ-5) | «Вопросы из чата» |
| `GET /api/telegram` 🔒 | `TelegramStatus` | карточка Telegram |
| `POST /api/telegram/link` 🔒 | → `{ url, expiresInSec }` — открыть `url` (t.me/бот?start=код) в новой вкладке; 503 без бота | «Подключить Telegram» |
| `DELETE /api/telegram` 🔒 | → 204 | «Отключить» |
| `POST /api/telegram/test` 🔒 **[v0.2]** | → 204; 409 не подключено; 502 Telegram недоступен | «Отправить тест» |
| `GET /api/meta/fields` **[v0.2]** | поля мастера (то же, что `wizard-config.ts`) | на будущее: форма по конфигу с сервера |
| `GET /api/address/suggest?q=` 🔒 **[v0.3]** | `AddressSuggestion[]` (от 3 символов); 503 `suggest_unavailable` — сервис подсказок не ответил (это не «ничего не нашлось»); 429 — больше 60 в минуту | подсказки в поле «Адрес» |
| `GET /api/cadastre/{номер}` 🔒 **[v0.3]** | `CadastreLookup`; 422 — неверный формат номера | данные ЕГРН под полем «Кадастровый номер» |
| `POST /api/objects/preview` 🔒 **[v0.3]** | `{ type, values, photosCount }` → `{ readiness, breakdown, tips (до 4), pitfalls, blocking }` — тот же расчёт, что в отчёте (без окружения) | балл в боковой панели мастера |
| `GET /api/assistant` 🔒 **[v0.4]** | `{ greeting, quick: string[] }` | ИИ-менеджер на «Моих объектах» |
| `POST /api/assistant` 🔒 **[v0.4]** | `{ message }` → `ChatAnswer`; 429 — больше 30 вопросов за 10 минут | ИИ-менеджер: вопрос собственника по всем его объектам |

Чужие объекты и заявки всегда отвечают 404 (не 403) — чтобы нельзя было проверить, существует ли чужой id.

## Как устроен чат

1. Вопрос совпал с готовым (кнопки из `chat.quick`) или он про доходность/цену/документы/показ — готовый ответ из фактов, без ИИ (`answeredBy: "quick"`).
2. Иначе — модель, которой даны только публичные факты карточки. Ответ проверяется кодом: числа только из фактов, без «гарантий» и выдуманных свойств. Не прошёл — честный отказ (`"fallback"`) с предложением оставить контакт.
3. Телефоны, почта и @ники из вопроса вырезаются до отправки в модель.

Для готовых кнопок можно не ходить на сервер (ответы уже в `chat.quick`), но тогда вопрос не попадёт в статистику «Вопросы из чата». Рекомендация: отправлять и их.

## ИИ-менеджер в кабинете [v0.4]

Помощник собственника по всем его объектам (`backend-v2/app/services/assistant.py`). В отличие от чата покупателя видит закрытое: балл готовности, «что даст баллы», подводные камни, черновики, число заявок. Контакты покупателей в модель не передаются.

1. Готовые вопросы (`quick`) — ответ собирается из отчётов правилами, без ИИ (`"quick"`).
2. Свободный вопрос — модель по сводке объектов, с теми же проверками, что в чате (числа только из сводки, без «гарантий»).
3. Модель не ответила или ответ не прошёл проверку: если в вопросе назван объект («отель», «Тверская»), сводка по нему из отчёта (`"quick"`), иначе честный отказ со ссылкой на отчёты (`"fallback"`).

## Подключение фронтенда (сделано, 2026-12-09)

`frontend-v2` работает с бэкендом, если задана `NEXT_PUBLIC_API_BASE_URL=http://localhost:8001` (так его запускает `start-all.ps1`); без переменной — на моках, как раньше. Через API идут все экраны: вход и регистрация, мастер с фото, правка, удаление с отменой, отчёт (сам обновляется, пока ИИ пишет тексты), публикация, публичная страница со счётчиком просмотров, чат, заявки и статусы, Telegram. Сквозная проверка: `frontend-v2/tests/e2e/backend.spec.ts`.

Ниже — исходная памятка, по которой это сделано.

### Памятка

- **Прокси в Next** (рекомендуется): в `frontend-v2/next.config.ts`
  `async rewrites() { return [{ source: "/api/:path*", destination: "http://localhost:8001/api/:path*" }] }` —
  браузер ходит на свой же origin, cookie и CORS работают без настроек.
- **Серверные компоненты** (`app/(cabinet)/layout.tsx` и страницы, которые сейчас `await getObjects()` и т.д.) делают запрос с сервера Next, у которого нет cookie браузера. Нужно читать `cookies()` из `next/headers` и передавать заголовок `cookie` в `fetch` на `http://localhost:8001` напрямую, с `cache: "no-store"`. На 401 — `redirect("/")`.
- Замены заглушек: `lib/storage.ts` → `POST/PATCH /api/objects` и `GET /form`; `lib/leads.ts` → `POST .../leads`; `lib/auth.ts` → `/api/auth/*`; `TelegramCard` → `/api/telegram*`; `ChatWidget` → `POST .../chat`; балл в мастере — оставить временный расчёт как подсказку, а после сохранения показывать `readiness` с сервера.
- Демо-данные с теми же объектами, что в `mocks.ts`: `cd backend-v2 && python seed_demo.py`, вход `demo@kadastrio.ru` / `12345678`.

## Запланировано (ещё не описано)

- Загрузка фото и документов (сейчас поле «Сколько фото готово» — число).
- Аналоги для сравнения цены (3–5 объявлений, которые вводит собственник).
- Точечная проверка кадастрового номера в НСПД (только с российского IP, за флагом).
