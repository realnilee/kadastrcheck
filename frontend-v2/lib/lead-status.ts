"use client";

import { createStore } from "./local-store";
import type { LeadStatus } from "./types";

/** Статусы заявок, изменённые вручную (и у демо-заявок, и у пришедших со страницы). */
const store = createStore<{ id: string; status: LeadStatus }>("kadastrio_lead_status");

export const useLeadStatuses = store.useList;

export function setLeadStatus(id: string, status: LeadStatus): void {
  store.write([{ id, status }, ...store.read().filter((x) => x.id !== id)]);
}
