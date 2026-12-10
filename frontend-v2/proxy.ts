import { NextResponse, type NextRequest } from "next/server";

/**
 * Content-Security-Policy с одноразовым кодом (nonce) на каждый запрос.
 * Браузер выполнит только скрипты Next.js с этим кодом: чужой <script>, если его когда-нибудь
 * удастся вставить в страницу, не запустится и не отправит данные на сторонний сервер.
 * Next.js сам ставит nonce своим скриптам, читая этот заголовок из запроса (страницы поэтому
 * рендерятся динамически, см. app/layout.tsx).
 */
export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const isDev = process.env.NODE_ENV === "development";
  // Адрес бэкенда: браузер ходит туда за данными и фото
  let api = "";
  try {
    if (process.env.NEXT_PUBLIC_API_BASE_URL) api = new URL(process.env.NEXT_PUBLIC_API_BASE_URL).origin;
  } catch {}

  const csp = [
    "default-src 'self'",
    // 'unsafe-eval' нужен только в режиме разработки (отладка React)
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ""}`,
    // Стили: атрибуты style у React-компонентов и Leaflet, поэтому без nonce
    "style-src 'self' 'unsafe-inline'",
    // Фото — data:/blob: (миниатюры в браузере) и с бэкенда; тайлы карты — OpenStreetMap
    `img-src 'self' data: blob: https://tile.openstreetmap.org ${api}`.trim(),
    "font-src 'self'",
    `connect-src 'self' ${api}${isDev ? " ws: wss:" : ""}`.trim(),
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);
  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  matcher: [
    {
      // Страницы, но не статика, картинки и тестовый API
      source: "/((?!_next/static|_next/image|favicon.ico|mock-api).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
