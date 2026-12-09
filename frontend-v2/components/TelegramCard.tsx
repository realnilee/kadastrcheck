"use client";

import { useCallback, useEffect, useState } from "react";
import { apiLive, apiTelegramLink, apiTelegramStatus, apiTelegramTest, apiTelegramUnlink } from "@/lib/api-client";
import { createStore } from "@/lib/local-store";
import { T } from "@/lib/texts";
import type { TelegramStatus } from "@/lib/types";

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
  return apiLive ? <LiveTelegramCard preview={preview} /> : <LocalTelegramCard preview={preview} />;
}

/** Пример сообщения о заявке — одинаковый в обоих режимах. */
function MessagePreview({ preview }: { preview: TgPreview }) {
  return (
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
  );
}

const WAIT_POLL_MS = 3000;
const WAIT_MAX_POLLS = 60;

/** С бэкендом: настоящий бот. Ссылка на бота одноразовая; после «Запустить» в Telegram ждём подтверждения. */
function LiveTelegramCard({ preview }: { preview: TgPreview }) {
  const [st, setSt] = useState<TelegramStatus | null>(null);
  const [note, setNote] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [busy, setBusy] = useState(false);
  const fail = (x: unknown) => setNote(x instanceof Error ? x.message : T.ux.register.failed);

  const load = useCallback(() => apiTelegramStatus().then(setSt).catch(fail), []);
  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!waiting) return;
    let n = 0;
    const timer = window.setInterval(() => {
      n += 1;
      apiTelegramStatus()
        .then((s) => {
          setSt(s);
          if (s.connected || n >= WAIT_MAX_POLLS) {
            setWaiting(false);
            setNote("");
          }
        })
        .catch(() => null);
    }, WAIT_POLL_MS);
    return () => window.clearInterval(timer);
  }, [waiting]);

  function connect() {
    setBusy(true);
    // Окно открываем сразу по клику (иначе браузер заблокирует всплывающее), адрес подставим после ответа
    const win = window.open("", "_blank");
    apiTelegramLink()
      .then(({ url }) => {
        if (win) win.location.href = url;
        else window.open(url, "_blank");
        setWaiting(true);
        setNote(T.live.tg.waiting);
      })
      .catch((x) => {
        win?.close();
        fail(x);
      })
      .finally(() => setBusy(false));
  }

  function act(run: () => Promise<unknown>, ok: string) {
    setBusy(true);
    run()
      .then(() => {
        setNote(ok);
        return load();
      })
      .catch(fail)
      .finally(() => setBusy(false));
  }

  if (!st) return <div className="card mut">{note || T.wizard.loading}</div>;

  return (
    <>
      {st.connected ? (
        <div className="card">
          <div className="row spread">
            <h2 style={{ margin: 0 }}>{tg.title}</h2>
            <span className="chip ok">{tg.connected}</span>
          </div>
          {st.tgUsername ? (
            <p className="mut small" style={{ marginTop: 6 }}>
              {tg.account} <b>{st.tgUsername}</b>
            </p>
          ) : null}
          <p className="small">{tg.intro}</p>
          <MessagePreview preview={preview} />
          <div className="row" style={{ marginTop: 12 }}>
            <button type="button" className="btn sm" disabled={busy} onClick={() => act(apiTelegramUnlink, "")}>
              {tg.disconnect}
            </button>
            <button type="button" className="btn sm" disabled={busy} onClick={() => act(apiTelegramTest, T.live.tg.testSent)}>
              {tg.test}
            </button>
          </div>
        </div>
      ) : (
        <div className="card flat">
          <h3>{tg.notConnectedTitle}</h3>
          <p className="mut small">{st.botConfigured ? tg.notConnectedText : T.live.tg.notConfigured}</p>
          <button type="button" className="btn pri" disabled={busy || waiting || !st.botConfigured} onClick={connect}>
            {tg.connect}
          </button>
        </div>
      )}
      {note ? (
        <p className="small mut" role="status">
          {note}
        </p>
      ) : (
        <p className="mut small">{T.live.tg.liveNote}</p>
      )}
    </>
  );
}

/** Без бэкенда: только интерфейс, состояние в браузере. */
function LocalTelegramCard({ preview }: { preview: TgPreview }) {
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
