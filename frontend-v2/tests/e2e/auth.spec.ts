import { expect, test } from "@playwright/test";
import { MOCK_ONLY_REASON, SKIP_MOCK_ONLY } from "./helpers";

test.skip(SKIP_MOCK_ONLY, MOCK_ONLY_REASON);

test("кабинет закрыт без входа и открывается после входа", async ({ page }) => {
  await page.goto("/objects");
  await expect(page).toHaveURL(/\/$/);

  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page.locator("#email-err")).toHaveText("Заполните это поле.");
  await page.getByLabel("Почта").fill("не почта");
  await page.getByLabel("Пароль").fill("short");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page.locator("#email-err")).toContainText("name@example.com");
  await expect(page.locator("#password-err")).toContainText("не короче 8");

  await page.getByLabel("Почта").fill("anna@example.com");
  await page.getByLabel("Пароль").fill("12345678");
  await page.getByRole("button", { name: "Войти" }).click();
  await expect(page).toHaveURL(/\/objects$/);
  await expect(page).toHaveTitle("Мои объекты · КадастрИО");
});

test("регистрация подставляет имя, выход закрывает кабинет", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Зарегистрироваться" }).click();
  await page.getByLabel("Имя и фамилия").fill("Иван Сидоров");
  await page.getByLabel("Почта").fill("ivan@example.com");
  await page.getByRole("button", { name: "Создать кабинет" }).click();
  await expect(page.locator("h1").first()).toHaveText("Добрый день, Иван");

  await page.getByRole("button", { name: "Выйти" }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.goto("/leads");
  await expect(page).toHaveURL(/\/$/);
});

test("повреждённые данные в хранилище не ломают экран", async ({ page }) => {
  await page.goto("/");
  await page.evaluate(() => {
    localStorage.setItem("kadastrio_session_v2", JSON.stringify([{ email: "a@b.co" }]));
    localStorage.setItem("kadastrio_objects", '{"это":"не список"}');
    localStorage.setItem("kadastrio_leads", "не json");
  });
  await page.goto("/objects");
  await expect(page.locator("table.t tbody tr")).toHaveCount(4);
});
