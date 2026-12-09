"use client";

import { useEffect, useRef, useState } from "react";
import { apiAsk, apiLive } from "@/lib/api-client";
import { logQuestion } from "@/lib/chatlog";
import { T } from "@/lib/texts";
import type { ChatQuick } from "@/lib/types";

const c = T.pub.chat;
interface Msg {
  from: "bot" | "me";
  text: string;
}

/**
 * Помощник по объекту. Без бэкенда отвечает заготовленными ответами, на свободный ввод честно
 * говорит, что подключится позже. С бэкендом вопрос уходит на сервер: там готовый ответ из фактов
 * карточки или ответ ИИ, проверенный кодом (без выдуманных чисел и обещаний доходности).
 */
export function ChatWidget({ objectId, greeting, quick }: { objectId?: string; greeting: string; quick: ChatQuick[] }) {
  // Закрыт по умолчанию: открытый чат закрывает цену и форму заявки
  const [open, setOpen] = useState(false);
  const [msgs, setMsgs] = useState<Msg[]>([{ from: "bot", text: greeting }]);
  const [text, setText] = useState("");
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight;
  }, [msgs, open]);

  const [waiting, setWaiting] = useState(false);

  function ask(question: string, answer: string) {
    if (apiLive && objectId) return askServer(question);
    logQuestion(question);
    setMsgs((m) => [...m, { from: "me", text: question }, { from: "bot", text: answer }]);
  }

  /** Вопрос на сервер; там же он попадёт в статистику «Вопросы из чата» у владельца. */
  function askServer(question: string) {
    setMsgs((m) => [...m, { from: "me", text: question }, { from: "bot", text: T.live.chatThinking }]);
    setWaiting(true);
    apiAsk(objectId as string, question)
      .then((r) => r.answer)
      .catch((x) => (x instanceof Error && x.message ? x.message : T.live.chatError))
      .then((reply) => setMsgs((m) => [...m.slice(0, -1), { from: "bot", text: reply }]))
      .finally(() => setWaiting(false));
  }

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const q = text.trim();
    if (!q || waiting) return;
    ask(q, c.fallback);
    setText("");
  }

  return (
    <>
      <div className={open ? "chat open" : "chat"} id="chat" role="dialog" aria-label={c.title}>
        <header>
          <b>{c.title}</b>
          <small>{c.sub}</small>
        </header>
        <div className="msgs" ref={box} aria-live="polite">
          {msgs.map((m, i) => (
            <div key={i} className={m.from === "me" ? "m me" : "m bot"}>
              {m.text}
            </div>
          ))}
        </div>
        <div className="quick">
          {quick.map((q) => (
            <button key={q.question} type="button" disabled={waiting} onClick={() => ask(q.question, q.answer)}>
              {q.question}
            </button>
          ))}
        </div>
        <form onSubmit={submit}>
          <input placeholder={c.placeholder} value={text} onChange={(e) => setText(e.target.value)} aria-label={c.placeholder} />
          <button type="submit" className="btn pri">
            {c.send}
          </button>
        </form>
      </div>
      <button type="button" className="btn pri chatbtn lg" aria-expanded={open} aria-controls="chat" onClick={() => setOpen((o) => !o)}>
        {c.button}
      </button>
    </>
  );
}
