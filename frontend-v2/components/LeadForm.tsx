"use client";

import { useState } from "react";
import { FormattedInput } from "@/components/FormattedInput";
import { Modal } from "@/components/Modal";
import { Select } from "@/components/Select";
import { apiCreateLead, apiLive } from "@/lib/api-client";
import { addLead } from "@/lib/leads";
import { T } from "@/lib/texts";
import type { LeadRole } from "@/lib/types";
import { rules } from "@/lib/validators";

const f = T.pub.form;
type Key = "name" | "contact" | "consent";
const NONE: Record<Key, boolean> = { name: false, contact: false, consent: false };

/** Форма заявки покупателя. Пока нет бэкенда, заявка сохраняется в браузере. */
export function LeadForm({ objectId }: { objectId: string }) {
  const [name, setName] = useState("");
  const [contact, setContact] = useState("");
  const [role, setRole] = useState<LeadRole>("Покупатель");
  const [consent, setConsent] = useState(false);
  /** Ошибки поля показываем после того, как человек его покинул или нажал «Отправить» */
  const [shown, setShown] = useState(NONE);
  const [done, setDone] = useState(false);
  const [policy, setPolicy] = useState(false);

  const problems: Record<Key, string | null> = {
    name: name.trim() ? rules.name.validate(name.trim()) : f.errorName,
    contact: contact.trim() ? rules.contact.validate(contact.trim()) : f.errorContact,
    consent: consent ? null : f.errorConsent,
  };
  const err = (k: Key) => (shown[k] ? problems[k] : null);
  const touch = (k: Key) => setShown((s) => ({ ...s, [k]: true }));

  const [sendError, setSendError] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setShown({ name: true, contact: true, consent: true });
    if (problems.name || problems.contact || problems.consent) return;
    const lead = { name: name.trim(), contact: contact.trim(), role };
    setSendError(null);
    try {
      if (apiLive) await apiCreateLead(objectId, lead);
      else addLead({ objectId, ...lead });
    } catch (x) {
      setSendError(x instanceof Error ? x.message : T.pub.form.sendFailed);
      return;
    }
    setDone(true);
  }

  function reset() {
    setName("");
    setContact("");
    setConsent(false);
    setShown(NONE);
    setDone(false);
  }

  if (done) {
    return (
      <div role="status">
        <h3 style={{ marginTop: 16 }}>{f.doneTitle}</h3>
        <p className="mut">{f.doneText}</p>
        <button type="button" className="btn sm" onClick={reset}>
          {f.again}
        </button>
      </div>
    );
  }

  return (
    <form onSubmit={submit} noValidate>
      <h3 style={{ marginTop: 16 }}>{f.title}</h3>
      <div className="field">
        <label htmlFor="lead-name">{f.name}</label>
        <FormattedInput
          id="lead-name"
          rule={rules.name}
          placeholder={f.namePlaceholder}
          value={name}
          invalid={!!err("name")}
          describedBy={err("name") ? "lead-name-err" : undefined}
          onValueChange={setName}
          onBlur={() => touch("name")}
        />
        {err("name") ? (
          <p className="err" id="lead-name-err">
            {err("name")}
          </p>
        ) : null}
      </div>
      <div className="field">
        <label htmlFor="lead-contact">{f.contact}</label>
        <FormattedInput
          id="lead-contact"
          rule={rules.contact}
          placeholder={f.contactPlaceholder}
          value={contact}
          invalid={!!err("contact")}
          describedBy={err("contact") ? "lead-contact-err" : undefined}
          onValueChange={setContact}
          onBlur={() => touch("contact")}
        />
        {err("contact") ? (
          <p className="err" id="lead-contact-err">
            {err("contact")}
          </p>
        ) : (
          <div className="hint">{f.contactHint}</div>
        )}
      </div>
      <div className="field">
        <label htmlFor="lead-role">{f.role}</label>
        <Select
          id="lead-role"
          value={role}
          options={f.roles}
          placeholder={f.role}
          onChange={(v) => setRole(v as LeadRole)}
        />
      </div>
      <label className="check">
        <input
          type="checkbox"
          checked={consent}
          onChange={(e) => {
            setConsent(e.target.checked);
            touch("consent");
          }}
        />
        <span>
          {f.consent}{" "}
          <button type="button" className="linkbtn" onClick={() => setPolicy(true)}>
            {f.policy}
          </button>
        </span>
      </label>
      {err("consent") ? <p className="err">{err("consent")}</p> : null}
      {sendError ? (
        <p className="err" role="alert">
          {sendError}
        </p>
      ) : null}
      <button type="submit" className="btn pri lg" style={{ width: "100%", marginTop: 14 }}>
        {f.submit}
      </button>
      <p className="hint" style={{ textAlign: "center" }}>
        {f.reply}
      </p>
      {policy ? (
        <Modal title={T.ux.policy.title} onClose={() => setPolicy(false)}>
          <p className="mut">{T.ux.policy.text}</p>
          <div className="row" style={{ justifyContent: "flex-end", marginTop: 12 }}>
            <button type="button" className="btn pri" onClick={() => setPolicy(false)}>
              {T.ux.policy.close}
            </button>
          </div>
        </Modal>
      ) : null}
    </form>
  );
}
