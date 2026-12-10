import { expect, test } from "@playwright/test";
import { MOCK_ONLY_REASON, SKIP_MOCK_ONLY } from "./helpers";

test.skip(SKIP_MOCK_ONLY, MOCK_ONLY_REASON);

test("публичная страница открывается без входа, заявка отправляется", async ({ page }) => {
  await page.goto("/o/office-tverskaya");
  await expect(page).toHaveTitle(/Офис 120 м² на Тверской/);
  await page.getByRole("button", { name: /Политика/ }).click();
  await expect(page.locator(".modal")).toContainText("не размещён");
  await page.keyboard.press("Escape");
  await expect(page.locator(".modal")).toHaveCount(0);

  await page.getByLabel("Имя").fill("Тест Тестов");
  await page.getByLabel("Телефон или Telegram").fill("@testuser");
  await page.getByRole("checkbox").check();
  await page.locator("aside.lead button[type=submit]").click();
  await expect(page.locator("aside.lead [role=status]")).toContainText("Заявка отправлена");
});

test("без согласия заявка не уходит", async ({ page }) => {
  await page.goto("/o/office-tverskaya");
  await page.getByLabel("Имя").fill("Тест Тестов");
  await page.getByLabel("Телефон или Telegram").fill("@testuser");
  await page.locator("aside.lead button[type=submit]").click();
  await expect(page.locator("aside.lead .err").first()).toBeVisible();
});
