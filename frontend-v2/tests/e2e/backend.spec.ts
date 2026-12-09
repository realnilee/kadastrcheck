import { expect, test } from "@playwright/test";
import { PNG } from "./helpers";

/**
 * Сквозной сценарий с настоящим бэкендом (backend-v2): вход → объект в мастере с фото → отчёт →
 * публикация → публичная страница → чат и заявка → заявка в кабинете → удаление с отменой.
 *
 * Запуск (база e2e отдельная, рабочие данные не трогаются):
 *   cd backend-v2; $env:KADASTRIO_DB="e2e.db"; python seed_demo.py --reset --offline
 *   uvicorn app.main:app --port 8001          (с той же KADASTRIO_DB)
 *   cd frontend-v2; $env:NEXT_PUBLIC_API_BASE_URL="http://localhost:8001"; npx next dev -p 3001
 *   $env:BACKEND_V2="1"; $env:BASE_URL="http://localhost:3001"; npx playwright test backend
 */
test.skip(!process.env.BACKEND_V2, "нужен запущенный backend-v2 и фронтенд с NEXT_PUBLIC_API_BASE_URL (BACKEND_V2=1)");

// Уникальный дом в каждом прогоне, чтобы повторные запуски на той же базе не мешали друг другу
const HOUSE = String(Date.now() % 1000);
const ADDRESS = `Казань, ул. Баумана, ${HOUSE}`;
const ROW = `Баумана ${HOUSE}`;

test("полный путь собственника и покупателя через backend-v2", async ({ page, browser }) => {
  // Вход демо-аккаунтом
  await page.goto("/");
  await page.getByLabel("Почта").fill("demo@kadastrio.ru");
  // С бэкендом пароль не подставлен заранее (у настоящего кабинета свой пароль)
  await page.getByLabel("Пароль").fill("12345678");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page).toHaveURL(/\/objects$/);
  await expect(page.locator("h1").first()).toHaveText("Добрый день, Анна");
  await expect(page.locator("table.t tbody tr").first()).toBeVisible();
  const before = await page.locator("table.t tbody tr").count();

  // Отчёт демо-офиса считает сервер: подводный камень про НДС из базы знаний
  await page.goto("/objects/office-tverskaya");
  await expect(page.getByText("Продажа с НДС", { exact: false }).first()).toBeVisible();

  // Новый объект с двумя фото
  await page.goto("/new");
  await page.getByText("Частная", { exact: false }).first().click();
  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.getByLabel("Адрес").fill(ADDRESS);
  await page.getByLabel("Площадь, м²").fill("64");
  await page.getByLabel("Цена, ₽").fill("9500000");
  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.locator("input[type=file]").setInputFiles([
    { name: "a.png", mimeType: "image/png", buffer: PNG },
    { name: "b.png", mimeType: "image/png", buffer: PNG },
  ]);
  await expect(page.locator(".thumbs li")).toHaveCount(2);
  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.getByRole("button", { name: "Сохранить объект" }).click();
  await expect(page).toHaveURL(/\/objects$/);
  await expect(page.locator("table.t tbody tr")).toHaveCount(before + 1);

  // Отчёт с сервера и публикация
  const row = page.locator("table.t tbody tr", { hasText: ROW });
  await row.getByRole("link", { name: "Отчёт" }).click();
  await expect(page.locator(".crit").first()).toBeVisible();
  await page.getByRole("button", { name: "Опубликовать" }).click();
  await expect(page.getByRole("button", { name: "Снять с публикации" })).toBeVisible();
  const objectUrl = page.url();
  const objectId = objectUrl.split("/objects/")[1];

  // Покупатель без входа: страница, фото, чат, заявка
  const buyer = await browser.newPage();
  await buyer.goto(`/o/${objectId}`);
  await expect(buyer.locator("h1")).toContainText("64 м²");
  await expect(buyer.locator(".gal img")).toHaveCount(2);
  await expect(buyer.locator(".price")).toHaveText("9 500 000 ₽");
  await buyer.getByRole("button", { name: /Задать вопрос/ }).click();
  await buyer.getByRole("button", { name: "Сколько стоит объект?" }).click();
  await expect(buyer.locator(".chat .m.bot").last()).toContainText("9 500 000 ₽");
  await buyer.getByRole("button", { name: /Задать вопрос/ }).click();
  await buyer.getByLabel("Имя").fill("Тест Тестов");
  await buyer.getByLabel("Телефон или Telegram").fill("89001234567");
  await buyer.getByRole("checkbox").check();
  await buyer.locator("aside.lead button[type=submit]").click();
  await expect(buyer.locator("aside.lead [role=status]")).toContainText("Заявка отправлена");
  await buyer.close();

  // Заявка и вопрос видны владельцу
  await page.goto("/leads");
  await expect(page.locator("table.t")).toContainText("Тест Тестов");
  await expect(page.locator("table.t")).toContainText("+7 (900) 123-45-67");
  await expect(page.getByText("Сколько стоит объект", { exact: false }).first()).toBeVisible();

  // Удаление с отменой
  await page.goto("/objects");
  await page.locator("table.t tbody tr", { hasText: ROW }).getByRole("button", { name: /Удалить/ }).click();
  await expect(page.locator("table.t tbody tr", { hasText: ROW })).toHaveCount(0);
  await page.locator(".toast").last().getByRole("button", { name: "Отменить" }).click();
  await expect(page.locator("table.t tbody tr", { hasText: ROW })).toHaveCount(1);
});
