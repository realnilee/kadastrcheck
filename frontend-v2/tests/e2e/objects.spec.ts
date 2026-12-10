import { expect, test } from "@playwright/test";
import { MOCK_ONLY_REASON, SKIP_MOCK_ONLY, signIn } from "./helpers";

test.skip(SKIP_MOCK_ONLY, MOCK_ONLY_REASON);

test.beforeEach(async ({ page }) => {
  await signIn(page);
  await page.goto("/objects");
  await expect(page.locator("table.t tbody tr")).toHaveCount(4);
});

test("удаление объекта можно отменить, показатели обновляются", async ({ page }) => {
  const kpi = () => page.locator(".kpi b").first();
  await expect(kpi()).toHaveText("4");
  await page.getByRole("button", { name: /Удалить объект: Дом/ }).click();
  await expect(page.locator("table.t tbody tr")).toHaveCount(3);
  await expect(kpi()).toHaveText("3");
  await page.getByRole("button", { name: "Отменить" }).click();
  await expect(page.locator("table.t tbody tr")).toHaveCount(4);
  await expect(kpi()).toHaveText("4");
});

test("правка демо-объекта сохраняется и видна в списке", async ({ page }) => {
  await page.getByRole("link", { name: /Изменить данные объекта: Офис/ }).click();
  await expect(page).toHaveTitle("Изменение объекта · КадастрИО");
  await expect(page.getByLabel("Адрес")).toHaveValue("Москва, ул. Тверская, 18");
  await page.getByLabel("Адрес").fill("Москва, ул. Тверская, 20");
  await page.getByRole("button", { name: "Сохранить изменения" }).click();
  await expect(page).toHaveURL(/\/objects\/office-tverskaya$/);
  await expect(page.locator("h1").first()).toHaveText("Москва, ул. Тверская, 20");
  await page.goto("/objects");
  await expect(page.locator("table.t tbody tr").first()).toContainText("Тверская, 20");
});

test("поиск находит объект по адресу и открывает его", async ({ page }) => {
  await page.getByRole("button", { name: "Открыть поиск" }).click();
  await page.getByRole("combobox", { name: "Поиск по кабинету" }).fill("невск");
  await expect(page.locator(".pal-list li")).toHaveCount(1);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/objects\/flat-spb-78$/);
});

test("уведомления можно отметить прочитанными", async ({ page }) => {
  await page.getByRole("button", { name: /Уведомления/ }).click();
  await expect(page.locator(".pop .note-item").first()).toBeVisible();
  await page.getByRole("button", { name: "Отметить прочитанными" }).click();
  await expect(page.locator(".pop")).toContainText("Новых уведомлений нет");
});

test("статус заявки меняется, счётчик в меню обновляется", async ({ page }) => {
  await page.goto("/leads");
  const badge = page.locator(".side a em");
  await expect(badge).toHaveText("3");
  await page.getByRole("combobox", { name: /Статус заявки от/ }).first().click();
  await page.getByRole("option", { name: "Закрыта" }).click();
  await expect(badge).toHaveText("2");
});

test("запрос юристу требует выбрать объект", async ({ page }) => {
  await page.getByRole("button", { name: "Запросить" }).click();
  await page.getByRole("button", { name: "Записать запрос" }).click();
  await expect(page.locator(".modal .err")).toHaveText("Выберите хотя бы один объект.");
  await page.getByRole("checkbox").first().check();
  await page.getByRole("button", { name: "Записать запрос" }).click();
  await expect(page.locator(".toast").last()).toContainText("Запрос записан");
  await page.keyboard.press("Escape");
});

test("карта: все объекты с координатами, без подписи поверх карты", async ({ page }) => {
  await expect(page.locator(".leaflet-marker-icon")).toHaveCount(4);
  await expect(page.getByRole("button", { name: "С пробелами" })).toHaveCount(0);
  // Поверх карты подписи нет; «© OpenStreetMap» (условие лицензии) — в заголовке карточки
  await expect(page.locator(".mapcard .leaflet-control-attribution")).toHaveCount(0);
  await expect(page.locator(".mapcard .osm")).toHaveText("© OpenStreetMap");
  await expect(page.getByText("Без координат")).toHaveCount(0);
});

test("график заявок: 14 дней, сегодняшний столбец выделен", async ({ page }) => {
  const bars = page.locator(".px.wide > i");
  await expect(bars).toHaveCount(14);
  await expect(bars.last()).toHaveClass(/hot/);
  await expect(bars.last().locator("em")).toHaveText(new RegExp(`${new Date().getDate()}$`));
});

test("ИИ-менеджер: вопросы кликабельны, свободный вопрос отправляется (демо-режим)", async ({ page }) => {
  const box = page.locator(".chatc");
  await box.getByRole("button", { name: "Что исправить в первую очередь?" }).click();
  await expect(box.locator(".msgs .u").last()).toHaveText("Что исправить в первую очередь?");
  await expect(box.locator(".msgs .a").last()).toContainText("демо-режиме");
  await box.getByLabel("Спросите про объекты…").fill("Как продать быстрее?");
  await box.getByLabel("Спросите про объекты…").press("Enter");
  await expect(box.locator(".msgs .u").last()).toHaveText("Как продать быстрее?");
});

