"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { Icon, type IconName } from "@/components/Icon";
import { Modal } from "@/components/Modal";
import { apiLive, apiLogout } from "@/lib/api-client";
import { endSession, useAccount } from "@/lib/auth";
import { useCabinet, useLeadRows, useObjects } from "@/lib/cabinet";
import { createStore } from "@/lib/local-store";
import { T } from "@/lib/texts";
import { toast } from "@/lib/toast";

const NAV: { key: string; label: string; href: string; icon: IconName }[] = [
  { key: "objects", label: T.nav.objects, href: "/objects", icon: "building" },
  { key: "leads", label: T.nav.leads, href: "/leads", icon: "mail" },
  { key: "tg", label: T.nav.notifications, href: "/leads#telegram", icon: "send" },
];

const lawyerStore = createStore<{ ids: string[]; comment: string; at: number }>("kadastrio_lawyer");

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const user = useAccount(useCabinet().user);
  const newLeads = useLeadRows().filter((l) => l.status === "new").length;
  const [asking, setAsking] = useState(false);
  const isOn = (href: string) => !href.includes("#") && pathname.startsWith(href);

  async function logout() {
    if (apiLive) await apiLogout().catch(() => null);
    endSession();
    toast(T.ux.toast.loggedOut, { tone: "info" });
    router.push("/");
  }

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
      <nav aria-label={T.nav.sections}>
        <div className="sec">{T.nav.sections}</div>
        {NAV.map((n) => (
          <Link key={n.key} href={n.href} className={isOn(n.href) ? "on" : undefined} aria-current={isOn(n.href) ? "page" : undefined}>
            <Icon name={n.icon} />
            {n.label}
            {n.key === "leads" && newLeads > 0 ? <em aria-label={`новых: ${newLeads}`}>{newLeads}</em> : null}
          </Link>
        ))}
        <Link href="/new" className={pathname.startsWith("/new") ? "on" : undefined} aria-current={pathname.startsWith("/new") ? "page" : undefined}>
          <Icon name="plus" />
          {T.nav.add}
        </Link>
      </nav>
      <div className="promo">
        <b>{T.promo.title}</b>
        <p>{T.promo.text}</p>
        <button type="button" onClick={() => setAsking(true)}>
          {T.promo.button}
        </button>
      </div>
      <div className="me">
        <i>{user.initials}</i>
        <div>
          {user.name}
          <small>
            {T.ux.account.plan} «{user.plan}»
          </small>
        </div>
        <button type="button" className="ib sm" aria-label={T.ux.account.logout} title={T.ux.account.logout} onClick={logout}>
          <Icon name="logout" />
        </button>
      </div>
      {asking ? <LawyerRequest onClose={() => setAsking(false)} /> : null}
    </aside>
  );
}

function LawyerRequest({ onClose }: { onClose: () => void }) {
  const objects = useObjects();
  const l = T.ux.lawyer;
  const [ids, setIds] = useState<string[]>([]);
  const [comment, setComment] = useState("");
  const [err, setErr] = useState<string | null>(null);

  function send(e: React.FormEvent) {
    e.preventDefault();
    if (!ids.length) return setErr(l.pick);
    lawyerStore.write([{ ids, comment: comment.trim(), at: Date.now() }, ...lawyerStore.read()]);
    toast(T.ux.toast.lawyerSent);
    onClose();
  }

  return (
    <Modal title={l.title} onClose={onClose}>
      <form onSubmit={send} noValidate>
        <p className="mut small">{l.text}</p>
        {objects.length === 0 ? <p className="mut">{l.none}</p> : null}
        {objects.map((o) => (
          <label className="check" key={o.id}>
            <input
              type="checkbox"
              checked={ids.includes(o.id)}
              onChange={(e) => {
                setIds((cur) => (e.target.checked ? [...cur, o.id] : cur.filter((x) => x !== o.id)));
                setErr(null);
              }}
            />
            <span>{o.shortTitle}</span>
          </label>
        ))}
        <div className="field" style={{ marginTop: 10 }}>
          <label htmlFor="lawyer-comment">{l.comment}</label>
          <textarea id="lawyer-comment" rows={3} maxLength={500} placeholder={l.commentPlaceholder} value={comment} onChange={(e) => setComment(e.target.value)} />
        </div>
        {err ? (
          <p className="err" role="alert">
            {err}
          </p>
        ) : null}
        <div className="row" style={{ justifyContent: "flex-end", marginTop: 10 }}>
          <button type="button" className="btn" onClick={onClose}>
            {l.cancel}
          </button>
          <button type="submit" className="btn pri">
            {l.send}
          </button>
        </div>
      </form>
    </Modal>
  );
}
