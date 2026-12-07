"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { T } from "@/lib/texts";
import type { CurrentUser } from "@/lib/types";

const NAV = [
  { key: "objects", label: T.nav.objects, href: "/objects" },
  { key: "leads", label: T.nav.leads, href: "/leads" },
  { key: "tg", label: T.nav.notifications, href: "/leads#telegram" },
] as const;

export function Sidebar({ user, newLeads }: { user: CurrentUser; newLeads: number }) {
  const pathname = usePathname();
  const isOn = (href: string) => !href.includes("#") && pathname.startsWith(href);

  return (
    <aside className="side">
      <div className="logo">
        <i>К</i>
        {T.brand}
      </div>
      <div className="ws">
        {T.nav.workspace}
        <b>
          {user.name} · {user.role}
        </b>
      </div>
      <div className="sec">{T.nav.sections}</div>
      {NAV.map((n) => (
        <Link key={n.key} href={n.href} className={isOn(n.href) ? "on" : undefined}>
          {n.label}
          {n.key === "leads" && newLeads > 0 ? <em>{newLeads}</em> : null}
        </Link>
      ))}
      <Link href="/new" className={pathname.startsWith("/new") ? "on" : undefined}>
        {T.nav.add}
      </Link>
      <div className="promo">
        <b>{T.promo.title}</b>
        <p>{T.promo.text}</p>
        <button type="button">{T.promo.button}</button>
      </div>
      <div className="me">
        <i>{user.initials}</i>
        <div>
          {user.name}
          <small>Тариф «{user.plan}»</small>
        </div>
      </div>
    </aside>
  );
}
