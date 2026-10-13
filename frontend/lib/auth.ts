"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { fetchMe, logout as logoutRequest } from "./api";
import type { User } from "./types";

/** Общий guard для защищённых страниц ("/" и "/compare") — редиректит на /login,
 * если сессии нет, централизованно, чтобы не дублировать проверку в каждой странице. */
export function useRequireAuth() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    fetchMe()
      .then(setUser)
      .catch(() => router.replace("/login"))
      .finally(() => setChecked(true));
  }, [router]);

  async function logout() {
    await logoutRequest();
    router.replace("/login");
  }

  return { user, checked, logout };
}
