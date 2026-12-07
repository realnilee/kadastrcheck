"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useHasSession } from "@/lib/auth";
import { useHydrated } from "@/lib/local-store";
import { T } from "@/lib/texts";

/** Кабинет открыт только после входа: без «сессии» отправляем на экран входа. */
export function AuthGate({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const hydrated = useHydrated();
  const has = useHasSession();
  useEffect(() => {
    if (hydrated && !has) router.replace("/");
  }, [hydrated, has, router]);
  if (!hydrated || !has) return <div className="card mut" style={{ margin: 24 }}>{T.wizard.loading}</div>;
  return <>{children}</>;
}
