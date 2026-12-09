"use client";

import { createStore } from "./local-store";
import type { Lead } from "./types";

/** Заявки с публичной страницы хранятся в браузере, пока нет бэкенда. */
const store = createStore<Lead>("kadastrio_leads");

export const useLeads = store.useList;

export function addLead(lead: Omit<Lead, "id" | "createdAt" | "source" | "consent">): Lead {
  const full: Lead = { ...lead, id: `lead-${Date.now().toString(36)}`, createdAt: Date.now(), source: "page", consent: true };
  store.write([full, ...store.read()]);
  return full;
}
