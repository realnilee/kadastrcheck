"use client";

import { useEffect, useRef, useState } from "react";
import { apiAssistant, apiLive } from "@/lib/api-client";
import { T } from "@/lib/texts";

const t = T.objects.chat;
interface Msg {
  from: "bot" | "me";
  text: string;
  note?: string;
}

/**
 * ИИ-менеджер собственника на экране «Мои объекты». С бэкендом вопрос уходит на /api/assistant:
 * готовые вопросы отвечаются из отчётов объектов, свободные — моделью с проверкой фактов.
 * Без бэкенда (демо на моках) честно говорит, что ИИ не подключён.
 */
export function OwnerAssistant() {
  const [msgs, setMsgs] = useState<Msg[]>([{ from: "bot", text: t.greeting }]);
  const [text, setText] = useState("");
  const [waiting, setWaiting] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [msgs]);

  function ask(question: string) {
    const q = question.trim();
    if (!q || waiting) return;
    if (!apiLive) {
      setMsgs((m) => [...m, { from: "me", text: q }, { from: "bot", text: t.demo }]);
      return;
    }
    setMsgs((m) => [...m, { from: "me", text: q }, { from: "bot", text: t.thinking }]);
    setWaiting(true);
    apiAssistant(q)
      .then((r): Msg => ({ from: "bot", text: r.answer, note: r.answeredBy === "llm" ? t.noteLlm : r.answeredBy === "quick" ? t.noteReport : undefined }))
      .catch((x): Msg => ({ from: "bot", text: x instanceof Error && x.message ? x.message : t.error }))
      .then((reply) => setMsgs((m) => [...m.slice(0, -1), reply]))
      .finally(() => setWaiting(false));
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (waiting) return;
    ask(text);
    setText("");
  }

  return (
    <div className="card chatc">
      <div className="hd" style={{ marginBottom: 0 }}>
        {t.title}
      </div>
      <div className="msgs" ref={box} aria-live="polite">
        {msgs.map((m, i) => (
          <div key={i} className={m.from === "me" ? "u" : "a"}>
            {m.text}
            {m.note ? <small>{m.note}</small> : null}
          </div>
        ))}
      </div>
      <div className="sug">
        {t.suggestions.map((s) => (
          <button key={s} type="button" disabled={waiting} onClick={() => ask(s)}>
            {s}
          </button>
        ))}
      </div>
      <form className="inp" onSubmit={submit}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder={t.placeholder} aria-label={t.placeholder} maxLength={500} />
        <button type="submit" disabled={waiting || !text.trim()} aria-label={t.send}>
          ➤
        </button>
      </form>
    </div>
  );
}
