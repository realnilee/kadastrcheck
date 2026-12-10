import { expect, test } from "@playwright/test";
import { MOCK_ONLY_REASON, SKIP_MOCK_ONLY, PNG, signIn } from "./helpers";

test.skip(SKIP_MOCK_ONLY, MOCK_ONLY_REASON);

test.beforeEach(async ({ page }) => {
  await signIn(page);
  await page.goto("/new");
});

test("поля фильтруют ввод и показывают ошибки", async ({ page }) => {
  await page.getByText("Частная", { exact: false }).first().click();
  await page.getByRole("button", { name: /Дальше/ }).click();

  await page.getByLabel("Адрес").focus();
  await page.getByLabel("Площадь, м²").focus();
  await expect(page.locator("#f-address-err")).toHaveText("Заполните это поле.");

  await page.getByLabel("Площадь, м²").fill("12abc,567,8");
  await expect(page.getByLabel("Площадь, м²")).toHaveValue("12,56");
  await page.getByLabel("Цена, ₽").fill("18500000");
  await expect(page.getByLabel("Цена, ₽")).toHaveValue("18 500 000");
  await page.getByLabel("Кадастровый номер").fill("77:01:0001001:1234");
  await expect(page.getByLabel("Кадастровый номер")).toHaveValue("77:01:0001001:1234");
});

test("телефон в заявке форматируется маской", async ({ page }) => {
  await page.goto("/o/office-tverskaya");
  await page.getByLabel("Телефон или Telegram").fill("89001234567");
  await expect(page.getByLabel("Телефон или Telegram")).toHaveValue("+7 (900) 123-45-67");
});

test("объект с фото создаётся и получает публичную страницу", async ({ page }) => {
  await page.getByText("Частная", { exact: false }).first().click();
  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.getByLabel("Адрес").fill("Казань, ул. Баумана, 5");
  await page.getByLabel("Площадь, м²").fill("64");
  await page.getByLabel("Цена, ₽").fill("9500000");
  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.locator("input[type=file]").setInputFiles([
    { name: "a.png", mimeType: "image/png", buffer: PNG },
    { name: "b.png", mimeType: "image/png", buffer: PNG },
  ]);
  await expect(page.locator(".thumbs li")).toHaveCount(2);
  await expect(page.getByLabel("Сколько фото готово")).toHaveValue("2");
  await page.getByRole("button", { name: /Дальше/ }).click();
  await page.getByRole("button", { name: "Сохранить объект" }).click();
  await expect(page).toHaveURL(/\/objects$/);
  await expect(page.locator(".toast").last()).toContainText("Объект сохранён");

  await page.locator("table.t tbody tr").first().getByRole("link", { name: "Отчёт" }).click();
  await page.getByRole("link", { name: "Публичная страница" }).click();
  await expect(page.locator("h1")).toHaveText("Казань, ул. Баумана, 5");
  await expect(page.locator(".gal img")).toHaveCount(2);
  await expect(page.locator(".price")).toHaveText("9 500 000 ₽");
});

test("черновик не получает публичную страницу", async ({ page }) => {
  await page.goto("/o/house-12");
  await expect(page.locator("h1")).toHaveText("Страница пока не готова");
});

test("при нехватке места в браузере сохранение не падает, а объясняет причину", async ({ page }) => {
  // Забиваем localStorage до отказа: сначала крупными кусками, затем мелкими, чтобы не осталось места даже под черновик
  await page.evaluate(() => {
    for (const size of [100_000, 10_000, 1_000, 100, 10, 1]) {
      const chunk = "x".repeat(size);
      try {
        for (let i = 0; i < 100_000; i++) localStorage.setItem(`filler-${size}-${i}`, chunk);
      } catch {
        /* место закончилось, переходим к меньшему куску */
      }
    }
  });
  await page.getByText("Частная", { exact: false }).first().click();
  await page.getByRole("button", { name: "Сохранить черновик" }).click();
  await expect(page.locator("p[role=alert]")).toContainText("закончилось место");
});
