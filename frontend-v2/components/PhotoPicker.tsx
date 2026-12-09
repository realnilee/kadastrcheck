"use client";

import { useRef, useState } from "react";
import { apiLive } from "@/lib/api-client";
import { MAX_PHOTOS, toThumb } from "@/lib/photos";
import { T } from "@/lib/texts";

const t = T.ux.photos;

/** Загрузка фото в мастере: миниатюры хранятся в браузере, на сервер ничего не уходит (бэкенд подключится позже). */
export function PhotoPicker({ photos, onChange }: { photos: string[]; onChange: (photos: string[]) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function add(files: FileList | null) {
    if (!files?.length) return;
    setError(null);
    setBusy(true);
    const room = MAX_PHOTOS - photos.length;
    const next: string[] = [];
    let bad = 0;
    for (const f of [...files].slice(0, room)) {
      if (!f.type.startsWith("image/")) {
        bad++;
        continue;
      }
      try {
        next.push(await toThumb(f));
      } catch {
        bad++;
      }
    }
    setBusy(false);
    if (input.current) input.current.value = "";
    if (files.length > room) setError(t.limit);
    else if (bad) setError(t.bad);
    if (next.length) onChange([...photos, ...next]);
  }

  return (
    <div className="photos">
      <div className="row" style={{ gap: 8, marginBottom: 8 }}>
        <button type="button" className="btn sm" disabled={busy || photos.length >= MAX_PHOTOS} onClick={() => input.current?.click()}>
          {busy ? t.busy : t.add}
        </button>
        <span className="mut small">{t.count(photos.length, MAX_PHOTOS)}</span>
        <input ref={input} type="file" accept="image/*" multiple hidden onChange={(e) => add(e.target.files)} aria-label={t.add} />
      </div>
      {error ? (
        <p className="err" role="alert">
          {error}
        </p>
      ) : null}
      {photos.length ? (
        <ul className="thumbs">
          {photos.map((src, i) => (
            <li key={i}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={src} alt={`${t.alt} ${i + 1}`} />
              <button type="button" aria-label={`${t.remove} ${i + 1}`} onClick={() => onChange(photos.filter((_, j) => j !== i))}>
                ×
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      <p className="hint">{apiLive ? T.live.wizard.photos : t.note}</p>
    </div>
  );
}
