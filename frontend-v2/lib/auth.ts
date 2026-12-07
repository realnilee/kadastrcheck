/** Заглушка входа: любые данные пускают в кабинет. Настоящая авторизация будет на стороне бэкенда. */
const KEY = "kadastrio_session";

export function startSession(email: string): void {
  window.localStorage.setItem(KEY, JSON.stringify({ email, at: Date.now() }));
}

export function hasSession(): boolean {
  return window.localStorage.getItem(KEY) !== null;
}

export function endSession(): void {
  window.localStorage.removeItem(KEY);
}
