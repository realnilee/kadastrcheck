"use client";

import Link from "next/link";
import type { User } from "@/lib/types";

const NAV_ITEMS: { href: string; label: string; key: "single" | "compare" | "discover" }[] = [
  { href: "/", label: "Одна точка", key: "single" },
  { href: "/compare", label: "Сравнение точек", key: "compare" },
  { href: "/discover", label: "Автоподбор по району", key: "discover" },
];

interface Props {
  title: string;
  subtitle: string;
  active: "single" | "compare" | "discover";
  user: User;
  onLogout: () => void;
}

export function AppHeader({ title, subtitle, active, user, onLogout }: Props) {
  return (
    <header className="flex flex-wrap items-center gap-3 border-b border-slate-200 px-6 py-4">
      <div className="flex h-7 w-7 shrink-0 items-center justify-center bg-slate-900 text-[13px] font-semibold text-white">
        Л
      </div>
      <div className="min-w-0 flex-1">
        <h1 className="text-[15px] font-semibold leading-none tracking-tight text-slate-900">{title}</h1>
        <p className="mt-1 text-[13px] leading-none text-slate-500">{subtitle}</p>
      </div>
      <nav className="flex shrink-0 gap-1.5">
        {NAV_ITEMS.filter((item) => item.key !== active).map((item) => (
          <Link
            key={item.key}
            href={item.href}
            className="border border-slate-300 px-3 py-1.5 text-[13px] font-medium text-slate-700 transition-colors hover:border-slate-900 hover:text-slate-900"
          >
            {item.label}
          </Link>
        ))}
      </nav>
      <div className="flex shrink-0 items-center gap-3 border-l border-slate-200 pl-3">
        <span className="text-[13px] text-slate-500">{user.display_name}</span>
        <button onClick={onLogout} className="cursor-pointer text-[13px] font-medium text-slate-500 hover:text-slate-900">
          Выйти
        </button>
      </div>
    </header>
  );
}
