"use client";

import Link from "next/link";
import { GitCompare, MapPin, Sparkles } from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Одна точка", key: "single", icon: MapPin },
  { href: "/compare", label: "Сравнение", key: "compare", icon: GitCompare },
  { href: "/discover", label: "Автоподбор", key: "discover", icon: Sparkles },
] as const;

interface Props {
  active: "single" | "compare" | "discover";
}

/** Тёмный сайдбар — тёмный в обеих темах (как на референсе), в отличие от остального
 * интерфейса, который переключается между светлой/тёмной темой (см. lib/useTheme.ts). */
export function Sidebar({ active }: Props) {
  return (
    <aside className="flex w-56 shrink-0 flex-col bg-sidebar-bg px-3 py-5">
      <div className="mb-6 flex items-center gap-2.5 px-2">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-sm font-semibold text-white">
          Л
        </div>
        <div className="min-w-0">
          <div className="truncate text-[13px] font-semibold leading-tight text-sidebar-text-active">
            Аналитика локаций
          </div>
          <div className="truncate text-[11px] leading-tight text-sidebar-text">для офлайн-бизнеса</div>
        </div>
      </div>

      <nav className="flex flex-col gap-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = item.key === active;
          return (
            <Link
              key={item.key}
              href={item.href}
              className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${
                isActive
                  ? "bg-accent text-white"
                  : "text-sidebar-text hover:bg-sidebar-surface hover:text-sidebar-text-active"
              }`}
            >
              <Icon size={16} className="shrink-0" />
              {item.label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
