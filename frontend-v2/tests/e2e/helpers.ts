import type { Page } from "@playwright/test";

/** Включает «сессию» кабинета (на экране входа это делает форма). */
export async function signIn(page: Page, email = "anna@example.com"): Promise<void> {
  await page.goto("/");
  await page.evaluate((e) => localStorage.setItem("kadastrio_session_v2", JSON.stringify([{ email: e }])), email);
}

/** Маленький PNG для проверки загрузки фото. */
export const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
  "base64",
);
