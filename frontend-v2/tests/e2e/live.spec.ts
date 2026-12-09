import { expect, test } from "@playwright/test";

// Запускать на сервере с ENABLE_MOCK_API=1 и NEXT_PUBLIC_API_BASE_URL=http://localhost:3000/mock-api
test.skip(!process.env.LIVE_API, "нужен сервер в живом режиме (LIVE_API=1)");

test("вход, чтение данных, заявка и выход идут через API", async ({ page }) => {
  const calls: string[] = [];
  page.on("request", (q) => q.url().includes("/mock-api/") && calls.push(`${q.method()} ${new URL(q.url()).pathname}`));

  await page.goto("/");
  await page.getByLabel("Почта").fill("lena@example.com");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page).toHaveURL(/\/objects$/);
  await expect(page.locator("h1").first()).toHaveText("Добрый день, Анна");
  await expect(page.locator("table.t tbody tr")).toHaveCount(4);

  await page.goto("/o/office-tverskaya");
  await page.getByLabel("Имя").fill("Тест Тестов");
  await page.getByLabel("Телефон или Telegram").fill("@testuser");
  await page.getByRole("checkbox").check();
  await page.locator("aside.lead button[type=submit]").click();
  await expect(page.locator("aside.lead [role=status]")).toContainText("Заявка отправлена");

  await page.goto("/objects");
  await page.getByRole("button", { name: "Выйти" }).click();
  await expect(page).toHaveURL(/\/$/);
  expect(calls).toEqual(expect.arrayContaining(["POST /mock-api/api/auth/login", "POST /mock-api/api/public/objects/office-tverskaya/leads", "POST /mock-api/api/auth/logout"]));
});
