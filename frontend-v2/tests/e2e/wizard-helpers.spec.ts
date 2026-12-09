import { expect, test } from "@playwright/test";

/**
 * Помощь при вводе в мастере (режим с backend-v2): подсказки адреса, данные ЕГРН по кадастровому
 * номеру, балл с сервера, цена за м². Внешние сервисы (DaData/Photon, Росреестр) подменяются
 * перехватом запросов — проверяется интерфейс и бэкенд, а не доступность чужих серверов.
 * Запуск — как backend.spec.ts (BACKEND_V2=1, BASE_URL=http://localhost:3001).
 */
test.skip(!process.env.BACKEND_V2, "нужен запущенный backend-v2 и фронтенд с NEXT_PUBLIC_API_BASE_URL (BACKEND_V2=1)");

const HOUSE = String(Date.now() % 1000);
const ADDRESS = `г Москва, ул Тверская, д ${HOUSE}`;
const CAD = `77:01:0001064:${HOUSE}`;

test("подсказки адреса, данные ЕГРН и балл с сервера", async ({ page }) => {
  await page.route("**/api/address/suggest**", (route) =>
    route.fulfill({
      json: [
        { value: ADDRESS, lat: 55.7616, lng: 37.6093, exact: true, cadastral: CAD, source: "DaData" },
        { value: "г Москва, ул Тверская", lat: 55.76, lng: 37.61, exact: false, cadastral: null, source: "DaData" },
      ],
    }),
  );
  await page.route("**/api/cadastre/**", (route) =>
    route.fulfill({
      json: {
        found: true,
        source: "НСПД (Росреестр)",
        message: null,
        data: {
          cadastral: CAD, address: ADDRESS, areaM2: 118.4, purpose: "Нежилое", objectType: "Помещение",
          category: "Помещения", landCategory: null, cadastralCost: 41250000, lat: null, lng: null,
        },
      },
    }),
  );

  await page.goto("/");
  await page.getByLabel("Почта").fill("demo@kadastrio.ru");
  await page.getByLabel("Пароль").fill("12345678");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page).toHaveURL(/\/objects$/);

  await page.goto("/new");
  await page.getByText("Коммерческая", { exact: false }).first().click();
  await page.getByRole("button", { name: /Дальше/ }).click();

  // Подсказки: набор текста → список → выбор клавиатурой
  const address = page.getByRole("combobox", { name: "Адрес" });
  await address.pressSequentially("тверская", { delay: 20 });
  await expect(page.getByRole("option").first()).toHaveText(ADDRESS);
  await expect(page.getByRole("option").nth(1)).toContainText("без номера дома");
  await address.press("Enter");
  await expect(address).toHaveValue(ADDRESS);
  await expect(page.getByText("✓ Адрес найден на карте")).toBeVisible();
  // Кадастровый номер пришёл вместе с адресом
  await expect(page.getByLabel("Кадастровый номер")).toHaveValue(CAD);

  // Данные ЕГРН по номеру → «Подставить»
  await expect(page.getByText("Нашли в ЕГРН")).toBeVisible();
  await expect(page.locator(".egrn")).toContainText("118,4 м²");
  await expect(page.locator(".egrn")).toContainText("41 250 000 ₽");
  await page.getByRole("button", { name: "Подставить в карточку" }).click();
  await expect(page.getByLabel("Площадь, м²")).toHaveValue("118,4");
  await expect(page.getByText("✓ Сверено с ЕГРН")).toBeVisible();

  // Цена за м² и балл с сервера
  await page.getByLabel("Цена, ₽").fill("23680000");
  await expect(page.getByText("≈ 200 000 ₽ за м²")).toBeVisible();
  await expect(page.getByText("по тем же правилам, что и в отчёте", { exact: false })).toBeVisible();

  // На шаге фото нет ручного счётчика: число фото известно из загруженных
  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.getByRole("button", { name: /Дальше/ }).click();
  await expect(page.getByLabel("Сколько фото готово")).toHaveCount(0);
  await expect(page.getByText("Фото сохранятся вместе с объектом")).toBeVisible();

  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.getByRole("button", { name: "Сохранить объект" }).click();
  await expect(page).toHaveURL(/\/objects$/);

  // Отчёт сверил площадь с ЕГРН
  await page.locator("table.t tbody tr", { hasText: `Тверская ${HOUSE}` }).getByRole("link", { name: "Отчёт" }).click();
  await expect(page.getByText("Площадь совпадает с ЕГРН")).toBeVisible();

  // Убираем за собой
  page.on("dialog", (d) => d.accept());
  await page.getByRole("button", { name: /Удалить объект/ }).click();
  await expect(page).toHaveURL(/\/objects$/);
});
