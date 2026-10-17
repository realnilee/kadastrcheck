"use client";

import { useEffect, useState } from "react";

export type Theme = "light" | "dark";
const STORAGE_KEY = "theme";

function applyTheme(theme: Theme) {
  document.documentElement.setAttribute("data-theme", theme);
}

/** Тема — явный выбор пользователя (клик по переключателю), не системная настройка,
 * сохраняется в localStorage. Анти-мигание при загрузке страницы закрыто инлайн-
 * скриптом в app/layout.tsx (выполняется до гидратации React) — этот хук только
 * синхронизирует React-состояние с уже применённым на <html> значением. */
export function useTheme() {
  const [theme, setTheme] = useState<Theme>("light");

  useEffect(() => {
    const current = document.documentElement.getAttribute("data-theme");
    if (current === "dark" || current === "light") setTheme(current);
  }, []);

  function toggleTheme() {
    const next: Theme = theme === "dark" ? "light" : "dark";
    setTheme(next);
    applyTheme(next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // приватный режим браузера / заблокировано — тема всё равно применится, просто не сохранится
    }
  }

  return { theme, toggleTheme };
}
