"use client";

import { useState } from "react";
import { createStore } from "@/lib/local-store";
import { T } from "@/lib/texts";

const tg = T.leads.tg;

/** Состояние привязки Telegram: пока только интерфейс. Пустой список = «подключено», как в макете. */
const store = createStore<{ connected: boolean }>("kadastrio_telegram");

export interface TgPreview {
  object: string;
  who: string;
  contact: string;
  when: string;
}

export function TelegramCard({ preview }: { preview: TgPreview }) {
  const stored = store.useList();
  const connected = stored.length === 0 ? true : stored[0].connected;
  const [note, setNote] = useState("");

  const setConnected = (value: boolean) => {
    store.write([{ connected: value }]);
    setNote("");
  };

  return (
    <>
      {connected ? (
        <div className="card">
          <div className="row spread">
            <h2 style={{ margin: 0 }}>{tg.title}</h2>
            <span className="chip ok">{tg.connected}</span>
          </div>
          <p className="mut small" style={{ marginTop: 6 }}>
            {tg.account} <b>{tg.handle}</b>
          </p>
          <p className="small">{tg.intro}</p>
          <div className="tg">
            <b>{tg.messageTitle}</b>
            <br />
            {preview.object}
            <br />
            {preview.who}
            <br />
            {preview.contact}
            <br />
            <span className="mut small">{preview.when}</span>
          </div>
          <div className="row" style={{ marginTop: 12 }}>
            <button type="button" className="btn sm" onClick={() => setConnected(false)}>
              {tg.disconnect}
            </button>
            <button type="button" className="btn sm" onClick={() => setNote(tg.testSent)}>
              {tg.test}
            </button>
          </div>
          {note ? (
            <p className="small mut" role="status" style={{ marginTop: 10 }}>
              {note}
            </p>
          ) : null}
        </div>
      ) : (
        <div className="card flat">
          <h3>{tg.notConnectedTitle}</h3>
          <p className="mut small">{tg.notConnectedText}</p>
          <button type="button" className="btn pri" onClick={() => setConnected(true)}>
            {tg.connect}
          </button>
        </div>
      )}
      <p className="mut small">{tg.demoNote}</p>
    </>
  );
}
