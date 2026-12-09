"use client";

import { useEffect, useState } from "react";
import { apiCadastre, type CadastreLookup as Lookup } from "@/lib/api-client";
import { T } from "@/lib/texts";
import type { Values } from "@/lib/types";

const t = T.live.cadastre;
const NUMBER = /^\d{2}:\d{2}:\d{6,7}:\d+$/;
const num = (v: unknown) => Number(String(v ?? "").replace(/\s/g, "").replace(",", "."));
const money = (n: number) => `${Math.round(n).toLocaleString("ru-RU")} ₽`;

/**
 * Данные ЕГРН по кадастровому номеру (только с бэкендом). Как только номер введён полностью,
 * спрашиваем backend-v2 (Росреестр, запасной — DaData) и показываем найденное. Сами ничего не
 * перезаписываем: человек нажимает «Подставить». Подставленное сохраняется в скрытых полях
 * egrn*, и отчёт сверяет с ними введённую площадь.
 */
export function CadastralLookup({ number, values, onApply }: { number: string; values: Values; onApply: (patch: Values) => void }) {
  const [res, setRes] = useState<{ number: string; data: Lookup } | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const valid = NUMBER.test(number.trim());

  useEffect(() => {
    if (!valid) return;
    let alive = true;
    const timer = window.setTimeout(() => {
      apiCadastre(number.trim())
        .then((data) => {
          if (!alive) return;
          setRes({ number: number.trim(), data });
          setFailed(null);
        })
        .catch((x) => alive && setFailed(x instanceof Error ? x.message : t.error));
    }, 500);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [number, valid]);

  if (!valid) return null;
  if (failed) return <p className="hint">{failed}</p>;
  if (!res || res.number !== number.trim()) return <p className="hint">{t.loading}</p>;

  const { found, data, source, message } = res.data;
  if (!found || !data) {
    return (
      <div className="egrn warn" role="status">
        <b>{t.notFoundTitle}</b>
        <p className="small">{message ?? t.notFound}</p>
      </div>
    );
  }

  const applied = values.egrnSource === source && (data.areaM2 == null || num(values.egrnArea) === data.areaM2);
  const area = num(values.area);
  const areaDiffers = data.areaM2 != null && area > 0 && Math.abs(area - data.areaM2) / data.areaM2 > 0.05;

  function apply(takeArea: boolean) {
    if (!data || !source) return;
    const patch: Values = { egrnSource: source };
    if (data.areaM2 != null) patch.egrnArea = String(data.areaM2).replace(".", ",");
    if (data.address) patch.egrnAddress = data.address;
    if (data.purpose) patch.egrnPurpose = data.purpose;
    if (data.cadastralCost != null) patch.egrnCost = String(Math.round(data.cadastralCost));
    // Пустые поля карточки заполняем, заполненные — только по явной просьбе (площадь)
    if (data.address && !String(values.address ?? "").trim()) {
      patch.address = data.address;
      if (data.lat != null && data.lng != null) {
        patch.lat = String(data.lat);
        patch.lng = String(data.lng);
      }
    }
    if (data.areaM2 != null && (takeArea || !(area > 0))) patch.area = String(data.areaM2).replace(".", ",");
    onApply(patch);
  }

  return (
    <div className="egrn" role="status">
      <div className="row spread">
        <b>{t.foundTitle}</b>
        <span className="mut small">{source}</span>
      </div>
      <dl className="sum">
        {data.address ? (
          <>
            <dt>{t.address}</dt>
            <dd>{data.address}</dd>
          </>
        ) : null}
        {data.areaM2 != null ? (
          <>
            <dt>{t.area}</dt>
            <dd>{data.areaM2.toLocaleString("ru-RU")} м²</dd>
          </>
        ) : null}
        {data.purpose || data.objectType ? (
          <>
            <dt>{t.purpose}</dt>
            <dd>{[data.objectType, data.purpose].filter(Boolean).join(", ")}</dd>
          </>
        ) : null}
        {data.landCategory ? (
          <>
            <dt>{t.landCategory}</dt>
            <dd>{data.landCategory}</dd>
          </>
        ) : null}
        {data.cadastralCost != null ? (
          <>
            <dt>{t.cost}</dt>
            <dd>{money(data.cadastralCost)}</dd>
          </>
        ) : null}
      </dl>
      {message ? <p className="hint">{message}</p> : null}
      {areaDiffers ? (
        <p className="small" style={{ color: "var(--warn)" }}>
          {t.areaDiffers(area, data.areaM2 as number)}
        </p>
      ) : null}
      <div className="row" style={{ gap: 8, marginTop: 8 }}>
        {applied && !areaDiffers ? (
          <span className="chip ok">{t.applied}</span>
        ) : (
          <button type="button" className="btn sm" onClick={() => apply(false)}>
            {t.apply}
          </button>
        )}
        {areaDiffers ? (
          <button type="button" className="btn sm" onClick={() => apply(true)}>
            {t.takeArea}
          </button>
        ) : null}
      </div>
    </div>
  );
}
