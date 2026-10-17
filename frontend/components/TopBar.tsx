"use client";

import { LogOut } from "lucide-react";
import { ThemeToggle } from "./ThemeToggle";
import type { User } from "@/lib/types";

interface Props {
  title: string;
  subtitle: string;
  user: User;
  onLogout: () => void;
}

export function TopBar({ title, subtitle, user, onLogout }: Props) {
  return (
    <header className="flex shrink-0 items-center gap-4 border-b border-border bg-surface px-6 py-4">
      <div className="min-w-0 flex-1">
        <h1 className="truncate text-[15px] font-semibold leading-none tracking-tight text-text-primary">{title}</h1>
        <p className="mt-1 truncate text-[13px] leading-none text-text-secondary">{subtitle}</p>
      </div>
      <ThemeToggle />
      <div className="flex shrink-0 items-center gap-3 border-l border-border pl-4">
        <span className="text-[13px] text-text-secondary">{user.display_name}</span>
        <button
          onClick={onLogout}
          title="Выйти"
          className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-lg text-text-secondary transition-colors hover:bg-surface-muted hover:text-text-primary"
        >
          <LogOut size={16} />
        </button>
      </div>
    </header>
  );
}
