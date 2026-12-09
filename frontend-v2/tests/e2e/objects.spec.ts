import { expect, test } from "@playwright/test";
import { signIn } from "./helpers";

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

test("на карте показаны объекты с координатами, фильтр оставляет объекты с пробелами", async ({ page }) => {
  await expect(page.locator(".leaflet-marker-icon")).toHaveCount(4);
  await page.getByRole("button", { name: "С пробелами" }).click();
  await expect(page.locator(".leaflet-marker-icon")).toHaveCount(2);
});
