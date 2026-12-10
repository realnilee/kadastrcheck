"use client";

import { useRouter } from "next/navigation";
import { Fragment, useEffect, useState, type ReactNode } from "react";
import { FormattedInput } from "@/components/FormattedInput";
import { Meter } from "@/components/Meter";
import { PhotoPicker } from "@/components/PhotoPicker";
import { Select } from "@/components/Select";
import Link from "next/link";
import type { CssVars } from "@/lib/css";
import { AddressInput } from "@/components/AddressInput";
import { CadastralLookup } from "@/components/CadastralLookup";
import { apiCreateObject, apiLive, apiPreview, apiUpdateObject, ClientApiError, type PreviewScore } from "@/lib/api-client";
import { newObjectId, saveObject, useHydrated, useStoredObjects, type StoredObject } from "@/lib/storage";
import { T, typeLabels } from "@/lib/texts";
import { toast } from "@/lib/toast";
import { readinessLevel, type PropertyType } from "@/lib/types";
import {
  STEPS,
  fieldError,
  fieldsFor,
  isFilled,
  missingTips,
  readinessScore,
  type FieldDef,
  type FieldStep,
  type FieldValue,
  type Values,
} from "@/lib/wizard-config";

const w = T.wizard;
const TYPES: PropertyType[] = ["private", "commercial", "investment"];
const RING = { good: "#4be08a", gaps: "#ffb454", bad: "#ff6b7a" } as const;
const FIELD_STEPS: FieldStep[] = ["basic", "legal", "docs"];

/** Обёртка: ждёт браузер (черновик лежит в localStorage) и подставляет сохранённый объект. */
export function Wizard({ draftId, editId, seed }: { draftId?: string; editId?: string; seed?: StoredObject | null }) {
  const hydrated = useHydrated();
  const stored = useStoredObjects();
  if (!hydrated) return <div className="card mut">{w.loading}</div>;
  const id = editId ?? draftId;
  const saved = id ? stored.find((o) => o.id === id && !o.deleted) : undefined;
  // Изменённая копия в браузере важнее исходных демо-данных; с бэкендом объект приходит с сервера (seed)
  const base = saved ?? (seed && seed.id === id ? seed : undefined);
  if (editId && !base) {
    return (
      <div className="card" style={{ maxWidth: 640 }}>
        <p className="mut">{T.ux.edit.notFound}</p>
        <Link className="btn" href="/objects">
          {T.report.toList}
        </Link>
      </div>
    );
  }
  return <WizardForm key={`${editId ? "e" : "d"}-${base?.id ?? "new"}`} draft={base} editing={!!editId} />;
}

const isEmpty = (v: FieldValue | undefined) => typeof v !== "string" || v.trim() === "";

/** Текст ошибки поля: обязательное и пустое, либо заполненное некорректно. */
function problemOf(f: FieldDef, v: FieldValue | undefined): string | null {
  if (f.required && isEmpty(v)) return T.validation.required;
  return fieldError(f, v);
}

function FieldInput({
  f,
  value,
  error,
  onChange,
  onBlur,
  custom,
  after,
}: {
  f: FieldDef;
  value: FieldValue | undefined;
  error: string | null;
  onChange: (key: string, v: FieldValue) => void;
  onBlur: (key: string) => void;
  /** Своё поле ввода вместо стандартного (адрес с подсказками) */
  custom?: (props: { id: string; invalid: boolean; describedBy?: string }) => ReactNode;
  /** Блок под полем (данные ЕГРН, цена за м²) */
  after?: ReactNode;
}) {
  const id = `f-${f.key}`;
  const errId = `${id}-err`;
  const describedBy = error ? errId : undefined;

  if (f.kind === "checkbox") {
    return (
      <div className="field">
        <label className="check" htmlFor={id}>
          <input id={id} type="checkbox" checked={value === true} onChange={(e) => onChange(f.key, e.target.checked)} />
          {f.label}
        </label>
      </div>
    );
  }

  const str = typeof value === "string" ? value : "";
  return (
    <div className="field">
      <label htmlFor={id}>{f.label}</label>
      {custom ? (
        custom({ id, invalid: !!error, describedBy })
      ) : f.kind === "select" ? (
        <Select
          id={id}
          value={str}
          options={f.options ?? []}
          placeholder={w.selectPlaceholder}
          invalid={!!error}
          describedBy={describedBy}
          onChange={(v) => onChange(f.key, v)}
          onBlur={() => onBlur(f.key)}
        />
      ) : f.kind === "textarea" ? (
        <textarea
          id={id}
          placeholder={f.placeholder}
          value={str}
          aria-invalid={!!error || undefined}
          aria-describedby={describedBy}
          onChange={(e) => onChange(f.key, f.rule ? f.rule.format(e.target.value) : e.target.value)}
          onBlur={() => onBlur(f.key)}
        />
      ) : (
        <FormattedInput
          id={id}
          rule={f.rule}
          value={str}
          placeholder={f.placeholder}
          invalid={!!error}
          describedBy={describedBy}
          onValueChange={(v) => onChange(f.key, v)}
          onBlur={() => onBlur(f.key)}
        />
      )}
      {error ? (
        <p className="err" id={errId}>
          {error}
        </p>
      ) : f.hint && !custom ? (
        <div className="hint">{f.hint}</div>
      ) : null}
      {after}
    </div>
  );
}

/** Что подменить, добавить или скрыть у отдельных полей шага. */
interface Slots {
  custom?: Record<string, (props: { id: string; invalid: boolean; describedBy?: string }) => ReactNode>;
  after?: Record<string, ReactNode>;
  /** Поле не показывается, но его блок after остаётся (ручной счётчик фото при загрузке на сервер) */
  hide?: string[];
}

/** Два поля с half подряд встают в одну строку. */
function renderFields(
  fields: FieldDef[],
  values: Values,
  errorFor: (f: FieldDef) => string | null,
  onChange: (key: string, v: FieldValue) => void,
  onBlur: (key: string) => void,
  slots: Slots = {},
): ReactNode[] {
  const out: ReactNode[] = [];
  let pair: FieldDef[] = [];
  const input = (f: FieldDef) =>
    slots.hide?.includes(f.key) ? (
      <div key={f.key}>{slots.after?.[f.key]}</div>
    ) : (
      <FieldInput
        key={f.key}
        f={f}
        value={values[f.key]}
        error={errorFor(f)}
        onChange={onChange}
        onBlur={onBlur}
        custom={slots.custom?.[f.key]}
        after={slots.after?.[f.key]}
      />
    );
  const flush = () => {
    if (!pair.length) return;
    out.push(
      <div className="two" key={pair[0].key}>
        {pair.map(input)}
      </div>,
    );
    pair = [];
  };
  for (const f of fields) {
    if (f.half) {
      pair.push(f);
      if (pair.length === 2) flush();
    } else {
      flush();
      out.push(input(f));
    }
  }
  flush();
  return out;
}

function WizardForm({ draft, editing }: { draft?: StoredObject; editing: boolean }) {
  const router = useRouter();
  const [type, setType] = useState<PropertyType | null>(draft?.type ?? null);
  const [values, setValues] = useState<Values>(draft?.values ?? {});
  const [photos, setPhotos] = useState<string[]>(draft?.photos ?? []);
  const [step, setStep] = useState(editing ? 1 : (draft?.step ?? 0));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  /** Поля, ошибки которых уже можно показывать: покинутые или проверенные кнопкой «Дальше» */
  const [touched, setTouched] = useState<Record<string, boolean>>({});

  const stepKey = STEPS[step].key;
  const [server, setServer] = useState<PreviewScore | null>(null);
  const [dirty, setDirty] = useState(false);
  // С бэкендом балл и подсказки считает сервер по тем же правилам, что и отчёт; без него — временный расчёт
  const score = type ? (apiLive && server ? server.readiness : readinessScore(type, values)) : 0;
  const level = readinessLevel(score);
  const tips = type
    ? apiLive && server
      ? server.tips.map((t) => ({ text: t.title, points: t.points }))
      : missingTips(type, values)
    : [];

  useEffect(() => {
    if (!apiLive || !type) return;
    let alive = true;
    const timer = window.setTimeout(() => {
      apiPreview(type, values, photos.length)
        .then((p) => alive && setServer(p))
        .catch(() => null); // не страшно: остаётся временный расчёт
    }, 500);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [type, values, photos.length]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = T.live.wizard.unsaved;
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const area = Number(String(values.area ?? "").replace(/\s/g, "").replace(",", "."));
  const price = Number(String(values.price ?? "").replace(/\s/g, ""));
  const perM2 = area > 0 && price > 0 && type !== "investment" ? `${Math.round(price / area).toLocaleString("ru-RU")} ₽` : null;
  const picker = (
    <PhotoPicker
      photos={photos}
      onChange={(next) => {
        setPhotos(next);
        setValue("photos", String(next.length));
      }}
    />
  );
  const slots: Slots = {
    after: {
      photos: picker,
      price: perM2 ? <div className="hint">{T.live.wizard.pricePerM2(perM2)}</div> : null,
      cadastral: apiLive ? (
        <CadastralLookup
          number={typeof values.cadastral === "string" ? values.cadastral : ""}
          values={values}
          onApply={(patch) => {
            setValues((prev) => ({ ...prev, ...patch }));
            setDirty(true);
          }}
        />
      ) : null,
    },
    custom: apiLive
      ? {
          address: (p) => (
            <AddressInput
              {...p}
              value={typeof values.address === "string" ? values.address : ""}
              picked={!!values.lat}
              placeholder={fieldsFor(type ?? "private", "basic").find((f) => f.key === "address")?.placeholder}
              onChange={(v) => {
                // Адрес правят руками — координаты из прошлой подсказки к нему уже не относятся
                setValues((prev) => ({ ...prev, address: v, lat: "", lng: "" }));
                setDirty(true);
                setError(null);
              }}
              onPick={(sug) => {
                // Побочные эффекты (сообщение) — вне функции обновления: React может вызвать её дважды
                const takeCadastral = !!sug.cadastral && !String(values.cadastral ?? "").trim();
                setValues((prev) => ({
                  ...prev,
                  address: sug.value,
                  lat: sug.lat != null ? String(sug.lat) : "",
                  lng: sug.lng != null ? String(sug.lng) : "",
                  ...(takeCadastral ? { cadastral: sug.cadastral as string } : {}),
                }));
                if (takeCadastral) toast(T.live.address.cadastralFromAddress, { tone: "info" });
                setDirty(true);
                setTouched((prev) => ({ ...prev, address: true }));
              }}
              onBlur={() => touch("address")}
            />
          ),
        }
      : undefined,
    // С бэкендом фото загружаются на сервер, и их число известно само — ручное поле не нужно
    hide: apiLive ? ["photos"] : undefined,
  };

  const errorFor = (f: FieldDef) => (touched[f.key] ? problemOf(f, values[f.key]) : null);

  function setValue(key: string, v: FieldValue) {
    setValues((prev) => ({ ...prev, [key]: v }));
    setDirty(true);
    setError(null);
  }

  function touch(key: string) {
    setTouched((prev) => (prev[key] ? prev : { ...prev, [key]: true }));
  }

  /** Поля шага с ошибками; их помечаем как проверенные, чтобы показать сообщения. */
  function badFields(fs: FieldStep): FieldDef[] {
    if (!type) return [];
    const bad = fieldsFor(type, fs).filter((f) => problemOf(f, values[f.key]));
    if (bad.length) setTouched((prev) => ({ ...prev, ...Object.fromEntries(bad.map((f) => [f.key, true])) }));
    return bad;
  }

  function persist(status: "draft" | "review") {
    if (!type) return;
    if (status === "review") {
      // Сохранить объект можно, только когда все шаги заполнены корректно
      for (const fs of FIELD_STEPS) {
        if (badFields(fs).length) {
          setStep(STEPS.findIndex((s) => s.key === fs));
          setError(w.errorFix);
          return;
        }
      }
    }
    const nextStatus = editing ? (draft?.status ?? "review") : status;
    const done = (id: string) => {
      setDirty(false);
      toast(editing ? T.ux.toast.edited : status === "draft" ? T.ux.toast.draftSaved : T.ux.toast.saved);
      router.push(editing ? `/objects/${id}` : "/objects");
      router.refresh();
    };
    if (!apiLive) {
      const id = draft?.id ?? newObjectId();
      if (!saveObject({ id, type, values, photos, step, status: nextStatus, updatedAt: Date.now() })) return setError(w.errorStorage);
      return done(id);
    }
    // С бэкендом: объект и фото сохраняются на сервере, он же заново проверяет поля и считает балл
    setSaving(true);
    const input = { type, values, photos, step, status: nextStatus };
    (draft?.id ? apiUpdateObject(draft.id, input) : apiCreateObject(input))
      .then((saved) => done(saved.id))
      .catch((x) => {
        setSaving(false);
        if (x instanceof ClientApiError && Object.keys(x.fields).length) {
          setTouched((prev) => ({ ...prev, ...Object.fromEntries(Object.keys(x.fields).map((k) => [k, true])) }));
          const bad = FIELD_STEPS.find((fs) => fieldsFor(type, fs).some((f) => f.key in x.fields));
          if (bad) setStep(STEPS.findIndex((s) => s.key === bad));
        }
        setError(x instanceof Error ? x.message : w.errorFix);
      });
  }

  function goNext() {
    if (!type) return setError(w.errorType);
    if (stepKey !== "type" && stepKey !== "check" && badFields(stepKey).length) return setError(w.errorFix);
    setError(null);
    setStep(step + 1);
  }

  return (
    <>
      <div className="path">
        {STEPS.map((s, i) => (
          <Fragment key={s.key}>
            {i > 0 ? <s>{"///"}</s> : null}
            <div className={`st ${i < step ? "done" : i === step ? "on" : ""}`}>
              <div className="ic">{i < step ? "✓" : s.icon}</div>
              {w.steps[s.key]}
            </div>
          </Fragment>
        ))}
      </div>

      <div className="lay">
        <div className="card">
          {stepKey === "type" ? (
            <>
              <h2>{w.typeTitle}</h2>
              <div className="types">
                {TYPES.map((t) => (
                  <label className="type" key={t}>
                    <input
                      type="radio"
                      name="type"
                      value={t}
                      checked={type === t}
                      onChange={() => {
                        setType(t);
                        setError(null);
                      }}
                    />
                    <b>{typeLabels[t]}</b>
                    <span className="mut small">{w.typeHints[t]}</span>
                  </label>
                ))}
              </div>
            </>
          ) : null}

          {type && stepKey !== "type" && stepKey !== "check" ? (
            <>
              <h2>{w.steps[stepKey]}</h2>
              {renderFields(fieldsFor(type, stepKey), values, errorFor, setValue, touch, slots)}
            </>
          ) : null}

          {type && stepKey === "check" ? (
            <>
              <h2>{w.checkTitle}</h2>
              <p className="mut small">{w.checkHint}</p>
              {FIELD_STEPS.map((fs) => (
                <div key={fs}>
                  <h3>{w.steps[fs]}</h3>
                  <dl className="sum">
                    {fieldsFor(type, fs).map((f) => {
                      const v = values[f.key];
                      return (
                        <Fragment key={f.key}>
                          <dt>{f.label}</dt>
                          <dd className={isFilled(f, v) || f.kind === "checkbox" ? undefined : "mut"}>
                            {f.kind === "checkbox" ? (v === true ? w.yes : w.no) : typeof v === "string" && v.trim() ? v : w.empty}
                          </dd>
                        </Fragment>
                      );
                    })}
                  </dl>
                </div>
              ))}
            </>
          ) : null}

          {error ? (
            <p className="small" role="alert" style={{ color: "var(--bad)" }}>
              {error}
            </p>
          ) : null}

          <div className="row spread" style={{ marginTop: 8 }}>
            {type ? (
              <button type="button" className="btn" disabled={saving} onClick={() => persist(editing ? "review" : "draft")}>
                {editing ? T.ux.edit.save : w.saveDraft}
              </button>
            ) : (
              <span />
            )}
            <div className="row">
              {step > 0 ? (
                <button type="button" className="btn" onClick={() => setStep(step - 1)}>
                  {w.back}
                </button>
              ) : null}
              {stepKey === "check" ? (
                <button type="button" className="btn pri" disabled={saving} onClick={() => persist("review")}>
                  {w.save}
                </button>
              ) : (
                <button type="button" className="btn pri" onClick={goNext}>
                  {w.nextPrefix} {w.next[stepKey]} →
                </button>
              )}
            </div>
          </div>
        </div>

        <aside className="card stick">
          <div
            className="ring sm"
            style={{ "--p": `${score}%`, "--c": RING[level], margin: "0 auto 12px" } as CssVars}
          >
            <span>{score}</span>
          </div>
          <h3 style={{ textAlign: "center" }}>{w.readiness.title}</h3>
          <p className="mut small" style={{ textAlign: "center" }}>
            {w.readiness.grows}
          </p>
          <div style={{ margin: "10px 0 4px" }}>
            <Meter value={score} />
          </div>
          {type ? (
            tips.length ? (
              <ul className="tips">
                {tips.map((t) => (
                  <li key={t.text}>
                    {t.text} <b className="mut">+{t.points}</b>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="small">{w.readiness.done}</p>
            )
          ) : (
            <p className="mut small">{w.readiness.pickType}</p>
          )}
          <p className="mut small" style={{ marginTop: 12 }}>
            {apiLive ? T.live.wizard.previewNote : w.readiness.temp}
          </p>
        </aside>
      </div>
    </>
  );
}
