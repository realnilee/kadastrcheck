/**
 * Тестовый сервер по docs/API_CONTRACT.md: отвечает моками, чтобы проверить слой запросов без бэкенда.
 * Включается только переменной ENABLE_MOCK_API=1; иначе отвечает 404. Использование:
 *   ENABLE_MOCK_API=1 NEXT_PUBLIC_API_BASE_URL=http://localhost:3000/mock-api npm run dev
 * Ошибки в формате бэкенда: {"detail": "текст"}.
 */
import { NextResponse, type NextRequest } from "next/server";
import { mockChatQuestions, mockDashboard, mockLeads, mockListings, mockObjects, mockReports, mockUser } from "@/lib/mocks";

type Ctx = { params: Promise<{ path: string[] }> };

const off = () => NextResponse.json({ detail: "Тестовый сервер выключен" }, { status: 404 });
const notFound = () => NextResponse.json({ detail: "Не найдено" }, { status: 404 });

async function handle(req: NextRequest, ctx: Ctx): Promise<NextResponse> {
  if (process.env.ENABLE_MOCK_API !== "1") return off();
  const parts = (await ctx.params).path; // например ["api", "objects", "office-tverskaya", "report"]
  if (parts[0] !== "api") return notFound();
  const [, a, b, c, d] = parts;
  const m = req.method;

  // Профиль целиком, как отдаёт backend-v2 (GET /api/me)
  if (a === "me" && m === "GET") return NextResponse.json({ ...mockUser, email: "anna@example.com" });
  if (a === "auth") {
    if (b === "me" && m === "GET") return NextResponse.json({ email: "anna@example.com", display_name: mockUser.name });
    if (b === "login" && m === "POST") {
      const body = (await req.json().catch(() => ({}))) as { email?: string; password?: string };
      if (!body.email || (body.password ?? "").length < 8) return NextResponse.json({ detail: "Неверный email или пароль" }, { status: 401 });
      const res = NextResponse.json({ email: body.email, display_name: mockUser.name });
      res.cookies.set("mock_session", "1", { httpOnly: true, sameSite: "lax", path: "/" });
      return res;
    }
    if (b === "logout" && m === "POST") {
      const res = NextResponse.json({ status: "ok" });
      res.cookies.delete("mock_session");
      return res;
    }
    if (b === "register" && m === "POST") return NextResponse.json({ status: "ok" }, { status: 201 });
  }
  if (a === "objects" && m === "GET") {
    if (!b) return NextResponse.json(mockObjects);
    const obj = mockObjects.find((o) => o.id === b);
    if (!obj) return notFound();
    if (!c) return NextResponse.json(obj);
    if (c === "report") return mockReports[b] ? NextResponse.json(mockReports[b]) : notFound();
  }
  if (a === "dashboard" && m === "GET") return NextResponse.json(mockDashboard);
  if (a === "leads") {
    if (b === "questions" && m === "GET") return NextResponse.json(mockChatQuestions);
    if (!b && m === "GET") return NextResponse.json(mockLeads);
    if (b && m === "PATCH") {
      const body = (await req.json().catch(() => ({}))) as { status?: string };
      return ["new", "work", "closed"].includes(body.status ?? "") ? NextResponse.json({ ok: true }) : NextResponse.json({ detail: "Неверный статус" }, { status: 422 });
    }
  }
  if (a === "public" && b === "objects" && c) {
    if (!d && m === "GET") return mockListings[c] ? NextResponse.json(mockListings[c]) : notFound();
    if (d === "leads" && m === "POST") {
      const body = (await req.json().catch(() => ({}))) as { consent?: boolean };
      if (body.consent !== true) return NextResponse.json({ detail: "Нужно согласие на обработку персональных данных" }, { status: 400 });
      return NextResponse.json({ id: `lead-${Date.now()}` }, { status: 201 });
    }
  }
  return notFound();
}

export { handle as GET, handle as POST, handle as PATCH, handle as DELETE };
