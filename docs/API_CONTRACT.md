# API_CONTRACT (черновик v0.1)

Договорённость между фронтендом (Павел) и бэкендом (Коля). Фронтенд сейчас работает на моках из `frontend-v2/lib/mocks.ts`. Типы лежат в `frontend-v2/lib/types.ts` и должны совпадать с этим файлом. Любое изменение сначала вносится сюда, потом в код.

**Статус:** черновик, составлен по экранам «Мои объекты» и «Отчёт». Остальные эндпоинты дописываются по мере готовности экранов (мастер, публичная страница, чат, заявки).

Общие правила:
- Формат JSON, кодировка UTF-8, поля в `camelCase`.
- Ошибки: `{ "error": "код", "message": "текст для показа" }` и соответствующий HTTP-статус.
- Деньги: фронтенд получает готовую строку `priceLabel` для показа; числовая цена добавится вместе с мастером.
- Юридические тексты, которые отдаёт бэкенд, помечаются `draft: true`, пока их не проверил юрист.

## Типы

```ts
type PropertyType  = "private" | "commercial" | "investment";
type ObjectStatus  = "published" | "review" | "draft";

interface PropertyObject {
  id: string;
  title: string;
  place: string;          // город или регион
  priceLabel: string;     // «18,5 млн ₽», «черновик»
  type: PropertyType;
  readiness: number;      // 0–100, считает бэкенд по правилам
  status: ObjectStatus;
  leads: number | null;   // null, если не опубликован
}

interface Dashboard {
  objectsInWork: number;  objectsDelta: string;
  leadsWeek: number;      leadsDelta: string;
  avgReadiness: number;   gapsCount: number;
  views: number;          viewsDelta: string;
  leadsByDay: { labels: string[]; values: number[]; hotIndex: number };
  sources: { label: string; share: number; color: string }[];  // share в %
  sourcesTotal: number;
  newLeads: number;       // число новых заявок для значка в меню
}

interface CurrentUser {
  name: string; firstName: string; initials: string; role: string; plan: string;
}
```

```ts
interface Report {
  objectId: string;
  summary: string;                 // краткий вывод под названием
  advantages: { title: string; text: string; source?: string }[];
  pitfalls: {
    severity: "bad" | "warn"; badge: string;   // «Блокирует сделку», «Влияет на цену»
    title: string; text: string;
    how?: string; source?: string;
    legalChecked?: boolean;        // проверено ли юристом; пока везде false
  }[];
  improvements: { points: number; title: string; text: string }[];
  texts: { key: string; label: string; body: string }[];   // объявление, для инвестора, короткий пост
  scoreBreakdown: { label: string; got: number; max: number }[];
  location: { walkability: string; floatTitle: string; floatSub: string; pills: string[] };
}
```

```ts
interface PublicListing {           // то, что видит покупатель без входа
  objectId: string;
  chips: { label: string; tone: "info" | "ok" | "acc" | "warn" }[];
  headline: string; address: string;
  facts: { value: string; label: string }[];
  about: string; advantages: string[]; mustKnow: string[];
  price: number; priceLabel: string; pricePerUnit: string;
  pins: { label: string; left: number; top: number; good: boolean }[];  // схема, позже координаты
  chat: { greeting: string; quick: { question: string; answer: string }[] };
}

interface LeadInput {               // тело заявки с публичной страницы
  name: string; contact: string;    // контакт: телефон или Telegram
  role: "Покупатель" | "Инвестор" | "Агент";
  consent: true;                    // согласие на обработку персональных данных (152-ФЗ), без него 400
}
```

```ts
type LeadStatus = "new" | "work" | "closed";

interface LeadRow {                 // строка списка заявок
  id: string; name: string; contact: string;
  role: "Покупатель" | "Инвестор" | "Агент";
  objectId: string;
  whenLabel: string;                // сейчас готовая строка, лучше отдавать ISO-время и форматировать на фронте
  status: LeadStatus;
}

interface ChatQuestion { text: string; count: number }   // частые вопросы из чата
```

## Эндпоинты (v0.1)

| Метод и путь | Ответ | Где используется |
|---|---|---|
| `GET /api/me` | `CurrentUser` | боковое меню, приветствие |
| `GET /api/objects` | `PropertyObject[]` | экран «Мои объекты» |
| `GET /api/dashboard?period=7d\|30d\|3m` | `Dashboard` | карточки, столбцы, источники |
| `GET /api/objects/{id}` | `PropertyObject` | шапка отчёта |
| `GET /api/public/objects/{id}` | `PublicListing` или `404` | публичная страница `/o/{id}` |
| `POST /api/public/objects/{id}/leads` | `LeadInput` → `201` | форма заявки |
| `POST /api/public/objects/{id}/chat` | `{ message }` → `{ answer }` (пока заглушка) | чат на странице |
| `GET /api/leads` | `LeadRow[]` | экран «Заявки» |
| `PATCH /api/leads/{id}` | `{ status: LeadStatus }` | смена статуса (в интерфейсе пока нет) |
| `GET /api/leads/questions` | `ChatQuestion[]` | блок «Вопросы из чата» |
| `GET /api/telegram` · `POST /api/telegram/link` · `DELETE /api/telegram` | статус, ссылка на бота, отключение | карточка «Уведомления в Telegram» |
| `GET /api/objects/{id}/report` | `Report` или `404`, если отчёт ещё не готов | экран «Отчёт» |

## Открытые вопросы к Коле

1. Авторизация: токен в заголовке или cookie? Пока на фронтенде заглушка (`frontend-v2/lib/auth.ts`).
2. Кто считает `delta` и проценты изменений: бэкенд или фронтенд из двух периодов?
3. Нужны ли координаты объекта в `PropertyObject` для карты (Leaflet) и в каком формате?
4. Отчёт: считается при сохранении объекта или по запросу? Если долго (ИИ), нужен статус «формируется» и опрос.
5. Публичная страница для объекта, созданного в мастере: строит бэкенд из его полей или нужен отдельный редактор?
6. Время заявки: отдавать ISO-строку, подпись («вчера») фронтенд делает сам. Согласны?
7. Откуда берутся источники заявок (страница, Telegram, соцсети, ссылка): ставит ли бэкенд метку при создании заявки?

## Запланировано (ещё не описано)

- Мастер: `POST /api/objects`, `PATCH /api/objects/{id}`, конфиги полей трёх типов.
