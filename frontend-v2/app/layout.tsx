import type { Metadata } from "next";
import { connection } from "next/server";
import { Toaster } from "@/components/Toaster";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "КадастрИО", template: "%s · КадастрИО" },
  description: "ИИ-менеджер по продаже недвижимости для собственников, арендодателей и агентов",
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // Страницы рендерятся на каждый запрос: только так Next.js ставит свежий nonce из CSP (proxy.ts)
  await connection();
  return (
    <html lang="ru" data-scroll-behavior="smooth">
      <body>
        {children}
        <Toaster />
      </body>
    </html>
  );
}
