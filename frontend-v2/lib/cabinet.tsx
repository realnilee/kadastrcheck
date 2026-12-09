"use client";

/**
 * Общие данные кабинета. Демо-данные приходят с сервера (lib/api.ts), а то, что пользователь
 * добавил, изменил или удалил в браузере, накладывается сверху. Так все экраны видят одно и то же.
 */
import { createContext, useContext, useMemo } from "react";
import { whenLabel } from "./format";
import { useLeads } from "./leads";
import { useLeadStatuses } from "./lead-status";
import { toPropertyObject, useStoredObjects } from "./storage";
import type { CurrentUser, Dashboard, LeadRow, PropertyObject } from "./types";

export interface CabinetData {
  user: CurrentUser;
  dashboard: Dashboard;
  objects: PropertyObject[];
  leads: LeadRow[];
  /** id объектов, у которых есть публичная страница */
  pageIds: string[];
}

const Ctx = createContext<CabinetData | null>(null);

export function CabinetProvider({ value, children }: { value: CabinetData; children: React.ReactNode }) {
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useCabinet(): CabinetData {
  const v = useContext(Ctx);
  if (!v) throw new Error("useCabinet вне CabinetProvider");
  return v;
}

/** Все видимые объекты: добавленные сверху, затем демо; изменённые демо-объекты заменены, удалённые скрыты. */
export function useObjects(): PropertyObject[] {
  const { objects: demo } = useCabinet();
  const stored = useStoredObjects();
  return useMemo(() => {
    const byId = new Map(stored.map((s) => [s.id, s]));
    const demoIds = new Set(demo.map((d) => d.id));
    const mine = stored.filter((s) => !s.deleted && !demoIds.has(s.id)).map(toPropertyObject);
    const rest = demo.flatMap((d) => {
      const s = byId.get(d.id);
      if (!s) return [d];
      if (s.deleted) return [];
      return [{ ...toPropertyObject(s), place: d.place, leads: d.leads, lat: d.lat, lng: d.lng }];
    });
    return [...mine, ...rest];
  }, [demo, stored]);
}

/** Заявки: пришедшие со страницы сверху, затем демо; статусы с учётом ручных изменений. */
export function useLeadRows(): LeadRow[] {
  const { leads: demo } = useCabinet();
  const pageLeads = useLeads();
  const overrides = useLeadStatuses();
  return useMemo(() => {
    const st = new Map(overrides.map((o) => [o.id, o.status]));
    const mine: LeadRow[] = pageLeads.map((l) => ({
      id: l.id,
      name: l.name,
      contact: l.contact,
      role: l.role,
      objectId: l.objectId,
      whenLabel: whenLabel(l.createdAt),
      status: "new",
    }));
    return [...mine, ...demo].map((r) => ({ ...r, status: st.get(r.id) ?? r.status }));
  }, [demo, pageLeads, overrides]);
}
