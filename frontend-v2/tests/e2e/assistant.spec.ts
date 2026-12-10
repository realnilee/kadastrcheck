import { expect, test } from "@playwright/test";

// ИИ-менеджер с настоящим бэкендом (запуск как backend.spec.ts: BACKEND_V2=1, BASE_URL=http://localhost:3001)
test.skip(!process.env.BACKEND_V2, "нужен запущенный backend-v2 (BACKEND_V2=1)");

test("ИИ-менеджер отвечает по объектам собственника", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Почта").fill("demo@kadastrio.ru");
  await page.getByLabel("Пароль").fill("12345678");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page).toHaveURL(/\/objects$/);

  const box = page.locator(".chatc");
  const answer = box.locator(".msgs .a").last();
  await box.getByRole("button", { name: "Какие объекты можно публиковать?" }).click();
  await expect(answer.locator("small")).toHaveText("По данным отчётов ваших объектов");
  await expect(answer).toContainText("«");

  await box.getByRole("button", { name: "Где новые заявки?" }).click();
  await expect(answer).toContainText(/заяв/);
});
