import type { Metadata } from "next";
import { Toaster } from "@/components/Toaster";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "КадастрИО", template: "%s · КадастрИО" },
  description: "ИИ-менеджер по продаже недвижимости для собственников, арендодателей и агентов",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru" data-scroll-behavior="smooth">
      <body>
        {children}
        <Toaster />
      </body>
    </html>
  );
}
