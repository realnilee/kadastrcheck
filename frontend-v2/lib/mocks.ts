/** Вымышленные данные из макета v2. Заменяются запросами к API Коли (см. lib/api.ts). */
import { readinessScore } from "./wizard-config";
import type { ChatQuestion, CurrentUser, Dashboard, LeadRow, PropertyObject, PublicListing, Report, Values } from "./types";

export const mockUser: CurrentUser = {
  name: "Анна Петрова",
  firstName: "Анна",
  initials: "АП",
  role: "собственник",
  plan: "Пилот",
};

const baseObjects: PropertyObject[] = [
  {
    id: "office-tverskaya",
    shortTitle: "Офис, Тверская 18",
    title: "Офис 120 м², Тверская 18",
    place: "Москва",
    priceLabel: "18,5 млн ₽",
    type: "commercial",
    readiness: 82,
    status: "published",
    leads: 6,
  },
  {
    id: "hotel-sosnovy-bor",
    shortTitle: "Эко-отель «Сосновый бор»",
    title: "Апарт-номера, эко-отель «Сосновый бор»",
    place: "Карелия",
    priceLabel: "от 4,2 млн ₽ за номер",
    type: "investment",
    readiness: 57,
    status: "published",
    leads: 5,
  },
  {
    id: "flat-spb-78",
    shortTitle: "Квартира, 78 м²",
    title: "3-комнатная квартира, 78 м²",
    place: "Санкт-Петербург",
    priceLabel: "14,9 млн ₽",
    type: "private",
    readiness: 64,
    status: "review",
    leads: 0,
  },
  {
    id: "house-12",
    shortTitle: "Дом, 12 соток",
    title: "Дом с участком, 12 соток",
    place: "Московская обл.",
    priceLabel: "черновик",
    type: "private",
    readiness: 28,
    status: "draft",
    leads: null,
  },
];

/** Вымышленные значения полей демо-объектов: по ним объект можно править, а отчёт и страницу строить по тем же правилам. */
const demoValues: Record<string, Values> = {
  "office-tverskaya": {
    address: "Москва, ул. Тверская, 18", area: "120", price: "18 500 000", cadastral: "77:01:0001001:1234",
    premisesKind: "Офис", noi: "260 000", tenants: "Есть арендатор, договор действует",
    tax: "Юрлицо, НДС", hasEgrn: false, photos: "8",
  },
  "hotel-sosnovy-bor": {
    address: "Республика Карелия, Сортавальский район, эко-отель «Сосновый бор»", area: "28", price: "4 200 000",
    format: "Эко-отель / экопарк", stage: "Стройка", hasEgrn: false, photos: "8",
  },
  "flat-spb-78": {
    address: "Санкт-Петербург, Невский проспект, 100, кв. 12", area: "78", price: "14 900 000",
    owners: "2", minors: false, matcap: true, hasEgrn: false, photos: "10",
  },
  "house-12": {
    address: "Московская область, Одинцовский район, д. Ивановка", area: "120", minors: false, matcap: false, hasEgrn: false,
  },
};

/** Готовность считается по тем же полям и весам, что и в мастере, поэтому таблица, сводка и мастер не расходятся. */
/** Ориентировочные координаты демо-адресов (для карты); настоящие придут от геокодинга на бэкенде. */
const demoCoords: Record<string, { lat: number; lng: number }> = {
  "office-tverskaya": { lat: 55.7637, lng: 37.6046 },
  "hotel-sosnovy-bor": { lat: 61.7036, lng: 30.6918 },
  "flat-spb-78": { lat: 59.9323, lng: 30.3394 },
  "house-12": { lat: 55.6783, lng: 37.2778 },
};

export const mockObjects: PropertyObject[] = baseObjects.map((o) => {
  const values = demoValues[o.id];
  return { ...o, ...demoCoords[o.id], values, readiness: values ? readinessScore(o.type, values) : o.readiness };
});

export const mockDashboard: Dashboard = {
  objectsInWork: 4,
  objectsDelta: "+1",
  leadsWeek: 11,
  leadsDelta: "↑ 38%",
  avgReadiness: 68,
  gapsCount: 2,
  views: 126,
  viewsDelta: "↑ 12%",
  // Последние 14 дней, последний столбец — сегодня (как считает бэкенд)
  leadsByDay: {
    labels: lastDaysLabels(14),
    values: [3, 6, 4, 8, 5, 2, 3, 5, 9, 16, 7, 11, 4, 6],
    hotIndex: 13,
  },
  sources: [
    { label: "Страница", share: 38, color: "#2b7bbf" },
    { label: "Telegram", share: 24, color: "#9cc9e8" },
    { label: "Соцсети", share: 18, color: "#f6d9bd" },
    { label: "Ссылка", share: 20, color: "#3b4350" },
  ],
  sourcesTotal: 34,
  newLeads: 3,
};

/**
 * Готовый отчёт есть только у одного демо-объекта (офис): тексты из макета v2.
 * Юридические формулировки не дописываются, они остаются черновиком (legalChecked: false).
 */
export const mockReports: Record<string, Report> = {
  "office-tverskaya": {
    objectId: "office-tverskaya",
    summary:
      "Объект готов к продаже. Три правки добавят до +17 баллов, а юридическая сторона требует внимания до выхода на сделку.",
    advantages: [
      {
        title: "Действующий арендатор до 2028 года",
        text: "Стабильный доход 260 000 ₽ в месяц: для инвестора это главный аргумент.",
      },
      {
        title: "Метро в 4 минутах пешком",
        text: "Плюс 14 организаций питания и 3 банка в радиусе 300 м.",
        source: "OpenStreetMap, на 02.12.2026",
      },
      {
        title: "Электрическая мощность 40 кВт",
        text: "Выше, чем у типичных офисов такой площади.",
      },
    ],
    pitfalls: [
      {
        severity: "bad",
        badge: "Блокирует сделку",
        title: "Нет актуальной выписки ЕГРН",
        text: "Покупатель и банк проверят права и обременения до задатка. Закажите выписку не старше 30 дней.",
        how: "заказ через Госуслуги, около 5 минут",
        legalChecked: false,
      },
      {
        severity: "warn",
        badge: "Влияет на цену",
        title: "Сделка с НДС: покупателю нужно заранее знать режим",
        text: "Для покупателя-неплательщика НДС цена фактически на 20% выше. Укажите режим в объявлении.",
        source: "Налоговый кодекс РФ",
        legalChecked: false,
      },
      {
        severity: "warn",
        badge: "Влияет на цену",
        title: "Договор аренды: проверьте право выкупа и срок уведомления",
        text: "Условия в договоре могут ограничить сделку или снизить интерес покупателей.",
      },
    ],
    improvements: [
      { points: 10, title: "Загрузить выписку ЕГРН", text: "Объявления с документами вызывают больше доверия." },
      { points: 5, title: "Добавить планировку и 4 фото", text: "Сейчас 4 фото, комфортный минимум 8." },
      { points: 2, title: "Сформулировать в описании доходность аккуратно", text: "Без гарантий и обещаний: только факты и допущения." },
    ],
    texts: [
      {
        key: "a",
        label: "Объявление",
        body: "Офис 120 м² в 4 минутах от метро на Тверской. Действующий арендатор, договор до 2028 года, 40 кВт электрической мощности. Цена 18,5 млн ₽. Документы готовы к показу.",
      },
      {
        key: "b",
        label: "Для инвестора",
        body: "Объект с действующим арендатором: поступления 260 000 ₽ в месяц по договору до 2028 года. Расчёт доходности зависит от налогового режима и расходов на содержание. Доходность не гарантируется.",
      },
      {
        key: "c",
        label: "Короткий пост",
        body: "Офис на Тверской, 120 м², с арендатором до 2028. Подробности по ссылке.",
      },
    ],
    scoreBreakdown: [
      { label: "Заполненность данных", got: 18, max: 20 },
      { label: "Документы", got: 12, max: 25 },
      { label: "Фото и материалы", got: 10, max: 15 },
      { label: "Юридическая чистота", got: 16, max: 20 },
      { label: "Локация", got: 18, max: 20 },
    ],
    location: {
      walkability: "проходимость 8,2",
      floatTitle: "Метро · 300 м",
      floatSub: "4 минуты пешком",
      pills: ["14 кафе", "3 банка", "Парковка рядом", "Остановки 2"],
    },
  },
};

/** Публичная страница есть только у офиса: текст из макета v2. */
export const mockListings: Record<string, PublicListing> = {
  "office-tverskaya": {
    objectId: "office-tverskaya",
    chips: [
      { label: "Коммерческая недвижимость", tone: "info" },
      { label: "С арендатором", tone: "ok" },
    ],
    headline: "Офис 120 м² на Тверской, 4 минуты от метро",
    address: "Москва, ул. Тверская, 18",
    facts: [
      { value: "120 м²", label: "площадь" },
      { value: "40 кВт", label: "мощность" },
      { value: "260 тыс. ₽", label: "арендный доход в месяц" },
      { value: "до 2028", label: "договор аренды" },
    ],
    about:
      "Офис в бизнес-центре на одной из самых проходимых улиц центра. Действующий арендатор, договор до 2028 года. Документы готовы к показу.",
    advantages: ["Метро в 4 минутах пешком", "Рядом кафе, банки, парковка", "Высокая электрическая мощность"],
    mustKnow: [
      "Продажа с НДС: уточните режим налогообложения покупателя.",
      "Проверьте договор аренды: срок уведомления и право выкупа.",
      "Выписка ЕГРН доступна по запросу.",
    ],
    price: 18500000,
    priceLabel: "18 500 000 ₽",
    pricePerUnit: "154 167 ₽ за м²",
    pins: [
      { label: "Тверская, 18", left: 50, top: 54, good: false },
      { label: "Метро · 300 м", left: 24, top: 30, good: true },
      { label: "Парковка", left: 78, top: 78, good: true },
    ],
    chat: {
      greeting:
        "Здравствуйте! Я могу рассказать про объект: площадь, арендатора, расположение. Что вас интересует?",
      quick: [
        {
          question: "Какой срок договора аренды?",
          answer:
            "Договор с действующим арендатором действует до 2028 года. Детали условий (индексация, право выкупа) собственник покажет при запросе.",
        },
        {
          question: "А какая будет доходность?",
          answer:
            "Гарантировать доходность я не могу. По данным собственника, арендный доход 260 000 ₽ в месяц. Итог зависит от налогов и расходов. Оставьте контакт, и собственник пришлёт расчёт с допущениями.",
        },
        {
          question: "Налоги при покупке",
          answer:
            "Продажа идёт с НДС, поэтому для покупателя-неплательщика цена фактически выше. Режим налогообложения уточните у собственника и юриста до задатка. Это не юридическая консультация.",
        },
        {
          question: "Как посмотреть объект",
          answer: "Оставьте контакт в форме рядом, собственник ответит в течение дня и согласует время показа.",
        },
        {
          question: "Что с документами",
          answer: "По данным собственника, документы готовы к показу. Выписка ЕГРН доступна по запросу.",
        },
      ],
    },
  },
};

/** Вымышленные заявки: по объектам столько же, сколько в таблице «Мои объекты» (офис 6, отель 5). */
export const mockLeads: LeadRow[] = [
  { id: "m1", name: "Игорь М.", contact: "+7 916 ··· 24 18", role: "Инвестор", objectId: "office-tverskaya", whenLabel: "сегодня 14:20", status: "new" },
  { id: "m2", name: "Марина К.", contact: "@marina_k", role: "Покупатель", objectId: "hotel-sosnovy-bor", whenLabel: "сегодня 11:02", status: "new" },
  { id: "m3", name: "ООО «Вектор»", contact: "+7 495 ··· 70 01", role: "Агент", objectId: "office-tverskaya", whenLabel: "вчера", status: "new" },
  { id: "m4", name: "Сергей Л.", contact: "+7 903 ··· 55 12", role: "Инвестор", objectId: "office-tverskaya", whenLabel: "вчера", status: "work" },
  { id: "m5", name: "Елена Т.", contact: "+7 921 ··· 80 40", role: "Инвестор", objectId: "hotel-sosnovy-bor", whenLabel: "3 дня назад", status: "closed" },
  { id: "m6", name: "Дмитрий П.", contact: "+7 926 ··· 31 07", role: "Покупатель", objectId: "office-tverskaya", whenLabel: "3 дня назад", status: "work" },
  { id: "m7", name: "Ольга Н.", contact: "@olga_n", role: "Инвестор", objectId: "hotel-sosnovy-bor", whenLabel: "4 дня назад", status: "work" },
  { id: "m8", name: "ИП Рябов", contact: "+7 812 ··· 44 63", role: "Агент", objectId: "hotel-sosnovy-bor", whenLabel: "4 дня назад", status: "work" },
  { id: "m9", name: "Павел Е.", contact: "+7 905 ··· 19 76", role: "Покупатель", objectId: "hotel-sosnovy-bor", whenLabel: "5 дней назад", status: "work" },
  { id: "m10", name: "Наталья С.", contact: "+7 960 ··· 02 58", role: "Покупатель", objectId: "office-tverskaya", whenLabel: "6 дней назад", status: "closed" },
  { id: "m11", name: "Андрей Г.", contact: "@andrey_g", role: "Покупатель", objectId: "office-tverskaya", whenLabel: "6 дней назад", status: "closed" },
];

export const mockChatQuestions: ChatQuestion[] = [
  { text: "Какие налоги при покупке", count: 5 },
  { text: "Можно ли посмотреть объект в выходные", count: 3 },
  { text: "Есть ли выписка ЕГРН", count: 3 },
];

/** Подписи последних n дней: число месяца, у понедельника ещё и день недели. */
function lastDaysLabels(n: number): string[] {
  const wd = ["Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб"];
  return Array.from({ length: n }, (_, i) => {
    const d = new Date(Date.now() - (n - 1 - i) * 86_400_000);
    return d.getDay() === 1 ? `${wd[1]} ${d.getDate()}` : String(d.getDate());
  });
}
