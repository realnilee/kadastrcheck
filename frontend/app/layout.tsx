import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Script from "next/script";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Оценка локации для бизнеса",
  description: "AI-анализ локации для открытия офлайн-бизнеса",
};

// Применяет сохранённую тему ДО гидратации React — иначе страница на мгновение
// показывает светлую тему и тут же перекрашивается в тёмную (см. lib/useTheme.ts).
const THEME_INIT_SCRIPT = `(function(){try{var t=localStorage.getItem('theme');if(t==='dark'||t==='light'){document.documentElement.setAttribute('data-theme',t);}}catch(e){}})();`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="ru"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
      // Атрибут data-theme добавляется инлайн-скриптом ДО гидратации (см. THEME_INIT_SCRIPT
      // ниже) — React ожидаемо увидит несовпадение с тем, что сам рендерил на сервере
      // (без data-theme). Это тот самый официально рекомендуемый способ пережить разницу
      // на известном, осознанном месте, а не прятать реальные баги гидратации в остальном дереве.
      suppressHydrationWarning
    >
      <body className="min-h-full flex flex-col">
        {/* beforeInteractive — специально для этого случая (нужно выполнить ДО гидратации
            React), в отличие от обычного <script> не триггерит предупреждение React о
            "script tag внутри дерева компонентов, который не выполнится при клиентском рендере". */}
        <Script id="theme-init" strategy="beforeInteractive">
          {THEME_INIT_SCRIPT}
        </Script>
        {children}
      </body>
    </html>
  );
}
